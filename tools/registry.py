"""Список инструментов хаба."""

TOOLS = [
    {
        "id": "home",
        "name": "Главная",
        "hint": "Сводка дня, виджеты и быстрые действия",
        "icon": "home",
    },
    {
        "id": "clipboard",
        "name": "Буфер обмена",
        "hint": "Всё, что копировал, — под рукой",
        "icon": "clipboard",
    },
    {
        "id": "notes",
        "name": "Заметки",
        "hint": "Быстрые записи на этом компьютере",
        "icon": "note",
    },
    {
        "id": "qrdrop",
        "name": "Обмен с телефоном",
        "hint": "Передача файлов и текста по Wi-Fi через QR-код",
        "icon": "qrdrop",
    },
    {
        "id": "sorter",
        "name": "Сортировка файлов",
        "hint": "Разложить папку по категориям",
        "icon": "folder",
    },
    {
        "id": "renamer",
        "name": "Переименование",
        "hint": "Массовое переименование файлов по правилам",
        "icon": "renamer",
    },
    {
        "id": "dupes",
        "name": "Дубликаты",
        "hint": "Одинаковые файлы по содержимому",
        "icon": "copies",
    },
    {
        "id": "bigfiles",
        "name": "Большие файлы",
        "hint": "Что занимает больше всего места",
        "icon": "weight",
    },
    {
        "id": "diskmap",
        "name": "Карта диска",
        "hint": "Что сколько места занимает",
        "icon": "pie",
    },
    {
        "id": "compare",
        "name": "Сравнение папок",
        "hint": "Что появилось и что изменилось",
        "icon": "diff",
    },
    {
        "id": "images",
        "name": "Сжатие картинок",
        "hint": "Конвертация, сжатие и изменение размера",
        "icon": "image",
    },
    {
        "id": "checksum",
        "name": "Хэши и пароли",
        "hint": "Контрольные суммы файлов и надёжные пароли",
        "icon": "checksum",
    },
    {
        "id": "cleanup",
        "name": "Уборка",
        "hint": "Старые файлы и пустые папки",
        "icon": "broom",
    },
    {
        "id": "trash",
        "name": "Корзина",
        "hint": "Что можно вернуть на место",
        "icon": "undo",
    },
    {
        "id": "monitor",
        "name": "Мониторинг ПК",
        "hint": "Что сейчас грузит компьютер",
        "icon": "pulse",
    },
    {
        "id": "about",
        "name": "О программе",
        "hint": "Версия, лицензия и исходный код",
        "icon": "info",
    },
]

NATIVE_TOOLS = [
    {
        "id": "file-search",
        "name": "Поиск файлов",
        "hint": "Поиск по локальному индексу выбранных папок",
        "icon": "search",
    },
    {
        "id": "backup",
        "name": "Резервные копии",
        "hint": "Создавай проверяемые копии файлов и папок",
        "icon": "copies",
    },
    {
        "id": "media",
        "name": "Медиа",
        "hint": "Конвертируй аудио и видео, работай со страницами PDF",
        "icon": "image",
    },
    {
        "id": "startup",
        "name": "Автозагрузка",
        "hint": "Управляй программами, которые запускаются при входе в Windows",
        "icon": "power",
    },
    {
        "id": "apps",
        "name": "Приложения",
        "hint": "Просматривай и обновляй приложения через WinGet",
        "icon": "apps",
    },
    {
        "id": "developer",
        "name": "Разработчику",
        "hint": "JSON, Regex, Base64, URL и сравнение кода",
        "icon": "renamer",
    },
    {
        "id": "automation",
        "name": "Сценарии",
        "hint": "Связывай инструменты Hub в автоматические сценарии",
        "icon": "flow",
    },
    {
        "id": "local-ai",
        "name": "Локальный ИИ",
        "hint": "Подключай модели Ollama и LM Studio",
        "icon": "message",
    },
]
NAV_GROUPS = (
    ("workspace", ("Workspace", "Рабочее"), "home", ("home", "notes", "clipboard", "qrdrop")),
    ("files", ("Files", "Файлы"), "folder",
     ("file-search", "backup", "sorter", "renamer", "dupes", "bigfiles", "diskmap", "compare", "images", "media", "checksum", "cleanup")),
    ("system", ("System", "Система"), "settings", ("trash", "monitor", "startup", "apps", "about")),
    ("tools", ("Tools", "Инструменты"), "flow", ("developer", "automation", "local-ai")),
)
