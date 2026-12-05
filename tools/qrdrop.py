"""Инструмент «Обмен с телефоном (QR-Drop)»: передача текста, заметок и файлов по Wi-Fi."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import socket
import stat
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

from tools import fileguard, paths

DATA_DIR = paths.DATA_DIR
INCOMING_DIR = DATA_DIR / "incoming"
SHARED_DIR = DATA_DIR / "shared"
INCOMING_TEXTS_FILE = DATA_DIR / "incoming_texts.json"

MAX_FILE_BYTES = 100 * 1024 * 1024
MAX_INCOMING_BYTES = 512 * 1024 * 1024
MAX_INCOMING_FILES = 1000
MAX_TEXT_BYTES = 64 * 1024
SESSION_SECONDS = 10 * 60
UPLOAD_SECONDS = 120
_upload_lock = threading.Lock()
_text_lock = threading.Lock()


class TransferError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class Session:
    def __init__(self):
        self.lock = threading.RLock()
        self.close()

    def start(self):
        with self.lock:
            self.close()
            self.token = secrets.token_urlsafe(24)
            self.deadline = time.monotonic() + SESSION_SECONDS

    def close(self):
        with self.lock:
            self.token = ""
            self.deadline = 0
            self.files = set()
            self.text = ""

    def active(self):
        with self.lock:
            if self.token and time.monotonic() < self.deadline:
                return True
            self.close()
            return False

    def allows(self, authorization):
        with self.lock:
            return (self.active() and authorization.isascii() and len(authorization) == 39
                    and secrets.compare_digest("Bearer " + self.token, authorization))

    def url(self, port):
        with self.lock:
            return get_drop_url(port) + "#" + self.token if self.active() else ""


def get_local_ip() -> str:
    """Определяет локальный IP-адрес компьютера в сети Wi-Fi/LAN."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        # 8.8.8.8 не опрашивается по сети, соединение сокета позволяет ОС выбрать интерфейс
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_drop_url(port: int = 8770) -> str:
    """Возвращает мобильный URL для подключения с телефона."""
    return f"http://{get_local_ip()}:{port}/drop"


def qr_png(url: str) -> bytes:
    """Скругляет модули, сохраняя квадратные ориентиры и белое поле QR."""
    from io import BytesIO

    import qrcode
    from PIL import Image, ImageDraw
    from qrcode.image.styledpil import StyledPilImage
    from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer, SquareModuleDrawer

    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=8, border=4)
    code.add_data(url)
    picture = code.make_image(image_factory=StyledPilImage, module_drawer=RoundedModuleDrawer(radius_ratio=.78),
                              eye_drawer=SquareModuleDrawer()).get_image().convert("RGBA")
    width, height = picture.size
    radius = min(24, width // 11)
    mask = Image.new("L", picture.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), radius=radius, fill=255)
    picture.putalpha(mask)
    with BytesIO() as data:
        picture.save(data, format="PNG")
        return data.getvalue()


def valid_filename(name: str) -> bool:
    return bool(name and name not in (".", "..") and not re.search(r'[\\/:*?"<>|\x00-\x1f\x7f]', name))


def _sanitize_filename(name: str, *, incoming=False) -> str:
    """Очищает имя файла от опасных символов и попыток обхода директорий."""
    basename = Path(name).name
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]+', "_", basename)
    if incoming:
        cleaned = cleaned[:110]
    cleaned = cleaned.strip(". ")
    if re.fullmatch(r"(?i:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³])",
                    cleaned.partition(".")[0].rstrip()):
        cleaned = "_" + cleaned
    return cleaned or "file_download"


def _load_incoming_texts() -> list[dict]:
    if not INCOMING_TEXTS_FILE.is_file():
        return []
    try:
        return json.loads(INCOMING_TEXTS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_incoming_texts(records: list[dict]) -> None:
    INCOMING_TEXTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = INCOMING_TEXTS_FILE.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(records[-50:], ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(INCOMING_TEXTS_FILE)


def save_incoming_text(text: str, source: str = "phone") -> dict:
    """Сохраняет полученный текст в истории QR-Drop."""
    clean_text = str(text or "").strip()
    if not clean_text:
        raise ValueError("Текст не может быть пустым")
    if len(clean_text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise TransferError("Сообщение слишком большое", 413)

    record = {
        "text": clean_text,
        "source": source,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "timestamp": int(datetime.now().timestamp()),
    }
    with _text_lock:
        texts = _load_incoming_texts()
        texts.append(record)
        _save_incoming_texts(texts)

    return record


def list_incoming_texts(limit: int = 20) -> list[dict]:
    """Возвращает список последних принятых сообщений."""
    texts = _load_incoming_texts()
    return list(reversed(texts))[:limit]


def save_incoming_file(raw_name, stream, length, active):
    """Сохраняет файл, переданный со смартфона, в папку data/incoming."""
    if not 0 <= length <= MAX_FILE_BYTES:
        raise TransferError("Файл слишком большой", 413)
    if not _upload_lock.acquire(blocking=False):
        raise TransferError("Дождись завершения текущей загрузки", 429)
    partial = None
    try:
        fileguard.parents(INCOMING_DIR.parent)
        INCOMING_DIR.mkdir(exist_ok=True)
        fileguard.parents(INCOMING_DIR)
        total = count = 0
        with os.scandir(INCOMING_DIR) as entries:
            for entry in entries:
                count += 1
                details = entry.stat(follow_symlinks=False)
                if stat.S_ISREG(details.st_mode):
                    total += details.st_size
                if count >= MAX_INCOMING_FILES or total + length > MAX_INCOMING_BYTES:
                    raise TransferError("Папка входящих заполнена", 507)
        if length > MAX_INCOMING_BYTES or length > shutil.disk_usage(INCOMING_DIR).free:
            raise TransferError("Недостаточно места для загрузки", 507)
        deadline = time.monotonic() + UPLOAD_SECONDS
        with tempfile.NamedTemporaryFile(dir=INCOMING_DIR, prefix=".qr-", suffix=".part", delete=False) as staged:
            partial = Path(staged.name)
            remaining = length
            while remaining:
                if not active():
                    raise TransferError("Сессия обмена закрыта", 401)
                if time.monotonic() >= deadline:
                    raise TransferError("Время загрузки истекло", 408)
                chunk = stream.read1(min(64 * 1024, remaining))
                if not chunk:
                    raise TransferError("Файл получен не полностью")
                staged.write(chunk)
                remaining -= len(chunk)
        if time.monotonic() >= deadline:
            raise TransferError("Время загрузки истекло", 408)
        if not active():
            raise TransferError("Сессия обмена закрыта", 401)
        fileguard.parents(INCOMING_DIR)
        filename = Path(_sanitize_filename(raw_name, incoming=True))
        target = INCOMING_DIR / filename
        for index in range(MAX_INCOMING_FILES + 1):
            try:
                if os.name == "nt":
                    partial.rename(target)
                else:
                    os.link(partial, target)
                break
            except FileExistsError:
                target = INCOMING_DIR / f"{filename.stem} ({index + 1}){filename.suffix}"
        else:
            raise TransferError("Не удалось выбрать свободное имя файла", 409)
        return {"name": target.name, "size": length}
    finally:
        try:
            if partial is not None:
                partial.unlink(missing_ok=True)
        finally:
            _upload_lock.release()


def list_incoming_files() -> list[dict]:
    """Возвращает список принятых файлов."""
    return _list_files(INCOMING_DIR, "incoming")


def list_shared_files() -> list[dict]:
    """Возвращает список файлов, доступных для скачивания на смартфон."""
    return _list_files(SHARED_DIR, "shared")


def _list_files(folder: Path, kind: str) -> list[dict]:
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for f in folder.iterdir():
        if not f.name.startswith("."):
            try:
                details = f.lstat()
                if fileguard.is_link(details) or not stat.S_ISREG(details.st_mode):
                    continue
                files.append({
                    "name": f.name,
                    "path": str(f),
                    "size": details.st_size,
                    "mtime": int(details.st_mtime),
                    "url": f"/api/drop/download?name={f.name}&type={kind}",
                })
            except OSError:
                continue
    files.sort(key=lambda x: x["mtime"], reverse=True)
    return files


def share_file(file_path: str) -> dict:
    """Добавляет файл с ПК в список файлов для скачивания на телефон."""
    src = Path(file_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Файл не найден: {file_path}")

    fileguard.check_safe_folder(src.parent)
    SHARED_DIR.mkdir(parents=True, exist_ok=True)

    dest = SHARED_DIR / _sanitize_filename(src.name)
    # Копируем файл в shared
    shutil.copy2(src, dest)
    stat = dest.stat()

    return {
        "name": dest.name,
        "path": str(dest),
        "size": stat.st_size,
        "url": f"/api/drop/download?name={dest.name}&type=shared",
    }


def unshare_file(name: str) -> bool:
    """Убирает файл из раздачи."""
    if not valid_filename(name):
        return False
    target = SHARED_DIR / name
    if target.is_file():
        target.unlink(missing_ok=True)
        return True
    return False


def get_info(port: int = 8770) -> dict:
    """Сводка данных для экрана обмена с телефоном."""
    ip = get_local_ip()
    return {
        "ip": ip,
        "port": port,
        "url": get_drop_url(port),
        "shared_files": list_shared_files(),
        "incoming_files": list_incoming_files(),
        "incoming_texts": list_incoming_texts(),
    }
