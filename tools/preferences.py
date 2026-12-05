"""Перенос и хранение настроек настольного Hub."""

import json
import re
import shutil
import stat
import tempfile
import threading
from pathlib import Path

from tools import paths
from tools.registry import NAV_GROUPS

RUST_DISKMAP = "hub-experimental-rust-diskmap"
UPDATE_CHANNEL = "hub-update-channel"
GLASS_VALUES = {
    "window-opacity": (1, 100, 55),
    # Keeps muted text readable on Glass surfaces over both black and white.
    "glass-transparency": (0, 12, 8),
    "glass-rim-width": (0, 6, 2),
    "glass-rim-light": (0, 100, 55),
    "glass-shadow": (0, 60, 28),
}
OPTIONS = {
    "hub-language": {"en", "ru"},
    "hub-theme": {"auto", "light", "dark"},
    "hub-style": {"glass", "material"},
    "hub-motion": {"on", "off"},
    "hub-glass": {"on", "off"},
    "desktop-glass": {"on", "off"},
    "hub-sound": {"on", "off"},
    "hub-accent": {"", "graphite", "ocean", "emerald", "lavender", "sand", "sunset", "pink"},
    "hub-onboarded": {"1"},
    "tray": {"on", "off"},
    RUST_DISKMAP: {"on", "off"},
    UPDATE_CHANNEL: {"stable", "beta"},
}
_lock = threading.RLock()
_NAV_GROUP_IDS = {group for group, _, _, _ in NAV_GROUPS}
_NAV_TOOL_IDS = {tool for _, _, _, tools in NAV_GROUPS for tool in tools}


def navigation(settings):
    source = settings.get("navigation")
    if not isinstance(source, dict):
        source = {}
    state = {}
    for key in ("removed", "hidden", "pinned", "collapsed"):
        entries = source.get(key)
        allowed = _NAV_GROUP_IDS if key == "collapsed" else _NAV_TOOL_IDS
        state[key] = list(dict.fromkeys(entry for entry in entries if isinstance(entry, str) and entry in allowed)
                          ) if isinstance(entries, list) else []
    unavailable = set(state["removed"])
    state["hidden"] = [tool for tool in state["hidden"] if tool not in unavailable]
    unavailable.update(state["hidden"])
    state["pinned"] = [tool for tool in state["pinned"] if tool not in unavailable]
    return state


def glass_value(key, stored):
    low, high, default = GLASS_VALUES[key]
    if isinstance(stored, str) and re.fullmatch(r"[0-9]{1,3}", stored):
        value = int(stored)
        if low <= value <= high:
            return value
    return default


def system_theme():
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            light, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
    except (ImportError, OSError):
        return "light"
    return "light" if light else "dark"


def read() -> dict:
    filename = paths.DATA_DIR / "preferences.json"
    with _lock:
        try:
            settings = json.loads(filename.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return {}
        return settings if isinstance(settings, dict) else {}


def update(values: dict) -> dict:
    with _lock:
        settings = read()
        settings.update({
            key: value for key, value in values.items()
            if isinstance(value, str) and (
                value in OPTIONS.get(key, ()) or
                key in GLASS_VALUES and str(glass_value(key, value)) == value or
                key == "hub-release-seen" and re.fullmatch(r"\d{1,5}(?:\.\d{1,5}){2,4}", value)
            )
        })
        if isinstance(values.get("navigation"), dict):
            settings["navigation"] = navigation(values)
        filename = paths.DATA_DIR / "preferences.json"
        temporary = filename.with_suffix(".tmp")
        temporary.write_text(json.dumps(settings), encoding="utf-8")
        temporary.replace(filename)
        return settings


def migrate(old_root: Path, target: Path) -> None:
    source = (old_root / "data").resolve(strict=True)
    if not (old_root / "server.py").is_file() or not source.is_dir():
        raise ValueError("Выбери папку старого Hub, в которой лежат server.py и data.")
    if target.exists():
        raise FileExistsError("У настольного Hub уже есть данные. Перенос отменён, чтобы их сохранить.")

    def ignore(folder, names):
        ignored = []
        for name in names:
            entry = (Path(folder) / name).lstat()
            if name.endswith((".lock", ".tmp")) or stat.S_ISLNK(entry.st_mode) or (
                getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            ):
                ignored.append(name)
        return ignored

    with tempfile.TemporaryDirectory(dir=target.parent, prefix="import-") as temporary:
        staged = Path(temporary) / "data"
        shutil.copytree(source, staged, ignore=ignore)
        for journal in staged.glob("trash/*/journal.json"):
            run = journal.relative_to(staged).parent
            old_files = source / run / "files"
            try:
                data = json.loads(journal.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if not isinstance(data, dict) or not isinstance(data.get("moved"), list):
                continue
            for item in data["moved"]:
                if not isinstance(item, dict) or not isinstance(item.get("to"), str):
                    continue
                stored = Path(item["to"])
                if stored.parent == old_files:
                    item["to"] = str(target / run / "files" / stored.name)
            journal.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        staged.rename(target)
