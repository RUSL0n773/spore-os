# Центр настроек и управление темами (`settings/`)

## 1. Структура файлов (`/opt/spore/settings/`)
* **`spore-settings.py`** — главное окно настроек (`920×620`, UI `#181a1e` / `#22252b`) с сайдбаром и `Gtk.Stack`. Принимает аргумент вкладки (`bar`, `look`, `wall`, `net`, `pwr`, `sys`, `lockscreen`).
* **`settings_core.py`** — ядро конфигурации (`~/.config/spore/appearance.json`, `wallpaper_schedule.json`). `apply_profile()` защищена `fcntl.flock(LOCK_NB)`, вызывает `ThemeApplyGuard`, перегенерирует тему, перезапускает `xfdesktop` и шлёт `SIGUSR1` в панель.
* **`theme_apply_guard.py`** — защита ввода на время смены темы: `lock()` (блокирует клики и клавиши через `python-xlib`, оставляя курсор подвижным), `verify_applied(timeout=1.0)`, `touch_top_window()` (`_NET_ACTIVE_WINDOW` + `Expose`) и `unlock()` в `finally:`.
* **`wm_theme_engine.py`** — перекраска заголовков и кнопок `xfwm4` (тайлы `title-1..5`, `top-left/right` с альфа-каналом и цветом текста в `themerc`).
* **`wall_scheduler.py`** — фоновый демон автосмены дневных/ночных обоев и светлой/тёмной темы по времени (проверка каждые 15–25 сек).
* **`spore-display.py`** — утилита разрешения экрана (`xrandr` + `cvt`) с 12-секундным таймером отката.
* **Вкладки интерфейса:** `page_bar.py`, `page_look.py`, `page_ui_mode.py`, `page_wall.py`, `page_themes.py`, `page_wm.py`, `page_lock.py`, `page_sys.py`.
