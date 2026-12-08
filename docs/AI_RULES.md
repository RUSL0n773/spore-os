# SPORE OS — Жёсткие правила и Anti-Footguns для AI-моделей

> **Внимание:** Прикрепляй этот файл первым в любом новом диалоге с AI перед редактированием кода SPORE OS.

## 1. Правила GTK3 CSS и графики
1. **Запрет на `!important` в GTK3 CSS:** GTK 3.24 не поддерживает `!important` и выдаёт `Theme parsing error: Junk at end of value`, отбрасывая правила ниже по файлу. Проверяй CSS через `Gtk.CssProvider().load_from_path(...)`.
2. **Обязательный селектор `:backdrop`:** Для выделения файлов и ярлыков в `Thunar` (`ExoIconView`) и на рабочем столе (`XfdesktopIconView`) всегда дублируй правила с `:selected:backdrop`, иначе при потере фокуса выделение станет серым.
3. **Прозрачные подписи ярлыков рабочего стола:** Для `XfdesktopIconView.view .label` и `XfdesktopIconView .label` явно сбрасывай `background-color: transparent; background-image: none; box-shadow: none; border: none;`, иначе появятся чёрные коробки под текстом.
4. **Порядок `show_all()` в `spore-bar.py`:** После `win.show_all()` обязательно вызывай `win.c_stack.set_visible_child_name("clock")`.
5. **Фиксация ширины часов:** Используй `font-feature-settings: "tnum";` для часов, чтобы при смене цифр не скакала ширина острова.

## 2. Управление процессами и X11
1. **Запуск фоновых процессов из Python:** Всегда передавай `stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL, start_new_session=True, close_fds=True`.
2. **Безопасный `pkill`:** Используй шаблон `pkill -f "[s]pore-bar.py"` или `pkill -x`, чтобы не убить саму подоболочку.
3. **Очистка дочерних процессов (`atexit`):** Любой фоновый `subprocess.Popen` внутри демона (`xfconf-query -m`) должен завершаться через `atexit.register(proc.terminate)`.
4. **Перезапуск `xfdesktop`:** Команда `xfdesktop --reload` не перечитывает `gtk.css`. Нужен полный перезапуск (`xfdesktop --quit` -> ожидание PID -> запуск нового `xfdesktop`).
5. **Не очищать кэш миниатюр при `SIGUSR1`:** В `spore-alttab.py` и `bar_preview.py` при получении `SIGUSR1` не вызывай `thumb_cache.clear()` или `_PB_CACHE.clear()`.

## 3. Системные интерфейсы и проверки
1. **Звук только через PipeWire / WirePlumber:** Не использовать `pactl` — только `pw-dump`, `pw-mon -N` и `wpctl`.
2. **Не тормозить смену обоев:** Не вызывать `sync_icons.py` и `gtk-update-icon-cache -f` внутри `_apply_profile_locked()` — достаточно `os.utime()` папки темы.
3. **Ключ обоев в `xfconf`:** Использовать `/backdrop/screen0/monitoreDP/workspace0/last-image`.
4. **Перезапуск панели:** `kill $(pgrep -f "[s]pore-bar.py") 2>/dev/null; sleep 0.2; nohup python3 /opt/spore/viget/spore-bar.py >/dev/null 2>&1 &`
