# SPORE OS — Постмортем: цвет выделения в Thunar/xfdesktop, перезапуск процессов и работа над ошибками

## 1. Что мы делали и какая была конечная цель
Мы настраивали единый визуальный стиль **SPORE OS** (Void Linux + XFCE4 + X11, Python 3.14 + GTK 3.24.52) так, чтобы:
1. При смене обоев цвет выделения файлов/папок на рабочем столе (`xfdesktop`) и в файловом менеджере (`Thunar`) автоматически перекрашивался под доминирующий акцент обоев.
2. Обновление происходило быстро, без падения верхней панели (`spore-bar.py`), без пропадания рабочего стола (`xfdesktop`) и без 4–5 кратных циклических перезагрузок.
3. Авторские иконки (`/opt/spore/icons/`) и шрифт рабочего стола (`IBM Plex Sans`) сохранялись при любом перестроении темы.

## 2. Где мы делали правки (карта затронутых файлов)
- `/opt/spore/spore-theme/spore-theme` — генератор темы `spore`, функция `render_gtk_css(accent)` (запись CSS-блока и селекторов `XfdesktopIconView` / `ExoIconView` с `:selected`, `:selected:focus`, `:selected:backdrop`).
- `/opt/spore/settings/settings_core.py` — ядро настроек: `apply_profile()`, `_apply_profile_locked()`, `_reload_gtk_selection()`, `set_wallpaper_now()`.
- `/opt/spore/viget/spore-bar.py` — кастомная верхняя панель (`watch_wallpaper()`, `_on_wall_changed()`, анти-дребезг событий `xfconf-query -m`).
- `~/.config/gtk-3.0/gtk.css` и `~/.config/gtk-3.0/settings.ini` — пользовательские стили и настройки GTK3.
- `/opt/spore/docs/icons-and-desktop-style.md` — документация по иконкам, `sync_icons.py`, шрифтам и GTK3 CSS.

## 3. На что ушло время и какие реальные ошибки мы допустили
1. **`!important` в GTK3 CSS:** в GTK3 CSS нет `!important`, из-за чего парсер выдавал `Theme parsing error: Junk at end of value` и сбрасывал правила ниже по файлу.
2. **Кэш `~/.config/gtk-3.0/gtk.css` в `thunar --daemon`:** GTK3 читает пользовательский `gtk.css` только при старте процесса. Пока в фоне висит старый `thunar --daemon`, новые окна открываются со старым цветом, пока демон не перезапущен (`pkill -9 -x thunar` + новый `thunar --daemon`).
3. **Отсутствие `:backdrop` в селекторах `ExoIconView`:** при потере фокуса окном Thunar выделение становилось серым. Диагностика через `GTK_DEBUG=interactive thunar --gapplication-replace` показала виджет `ExoIconView` в состоянии `backdrop | dir-ltr`.
4. **Переусложнение с темами-близнецами `spore-a` / `spore-b`:** попытка обойти перезапуск Thunar через подмену тем в `xfconf` создала гонки и дублирование функций в `settings_core.py`, потребовался откат на `.bak3`.
5. **Падение `xfdesktop` и `spore-bar.py`:** запуск `xfdesktop` без `start_new_session=True` и `close_fds=True` приводил к убийству дочернего процесса при выходе из Python; `pkill -f` без `[...]` убивал подоболочки с именем скрипта в аргументах.
6. **5-кратная перезагрузка при смене обоев:** `xfconf-query -m` отдавал 7 событий `"last-image"` подряд за 1 мс, ставя 7 задач в очередь `fcntl.flock`, а проверка пути обоев изначально обращалась к `monitor0` вместо реального `/backdrop/screen0/monitoreDP/workspace0/last-image`.

## 4. Итоговые правила разработки для SPORE OS
1. Никакого `!important` в GTK3 CSS; проверять синтаксис через `Gtk.CssProvider`.
2. Всегда указывать `:backdrop` для `ExoIconView` и `XfdesktopIconView`.
3. Запускать фоновые процессы из Python только с `start_new_session=True, close_fds=True` и `DEVNULL`.
4. Не использовать `pkill -f` по именам Python-скриптов — только PID-файлы или `pkill -x`.
5. Ставить анти-дребезг (`time.monotonic()`) на `xfconf-query -m` и использовать реальный ключ `/backdrop/screen0/monitoreDP/workspace0/last-image`.
6. Перед записью любого Python-файла проверять код через `ast.parse()` и `py_compile.compile()`.
