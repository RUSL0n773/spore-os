# Нативные приложения: Календарь SPORE и Виджеты

## 1. Календарь SPORE (`/opt/spore/calendar/`)
* **`spore-calendar.py`** — приложение на GTK3 + Cairo: 3 режима (**Месяц**, **Неделя**, **День** с линией текущего времени), селекторы месяца и года, управление категориями с палитрой цветов, поиск по тегам (`#Категория`), правый инспектор дня, режим `Single Instance` (`SIGUSR2`) и связь с поповером часов верхней панели.
* **`calendar_backend.py`** — хранилище `~/.config/spore/calendar.json`, синхронизация с `calendar/sync/events.json`, отслеживание темы и **генератор динамической SVG-иконки** (`calendar/icons/spore-calendar.svg`).
* **`calendar_api.py` / `calendar_daemon.py`** — локальный HTTP/JSON API на `127.0.0.1:47120` (с поддержкой CORS) для будущей интеграции с Google Календарём, Notion и Obsidian.

## 2. Виджеты рабочего стола (`/opt/spore/widgets/`)
* **`spore-widgets.py`** — фоновый демон виджетов (`Gdk.WindowTypeHint.DESKTOP`, `set_keep_below(True)`, реакция на `size-changed` и `SIGUSR1`) + галерея добавления (`--pick`).
* **`clock_render.py`** — Cairo-рендер циферблатов в стиле Apple (корпус `#0b0b0c`, авто-смена день/ночь и синхронизация секундной стрелки с акцентом из `bar_core.get_theme()`).
* **Форматы (`~/.config/spore/widgets.json`):** `clock_sq` (`168×168`), `city_sq` (`168×168`), `world_wide` (`356×168`, 4 города: Амстердам, Москва, Токио, Нью-Йорк).
