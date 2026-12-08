# SPORE OS — Итоговый Handoff: Фикс выделения `xfdesktop`, превью `Alt+Tab`/панели и `ThemeApplyGuard`

> **Актуальность:** Обновлено после закрытия багов с цветом выделения рабочего стола, сбросом миниатюр в `spore-alttab.py` и `bar_preview.py`, утечкой процессов `xfconf-query -m` и внедрением защиты ввода `ThemeApplyGuard`.

---

## 1. Новый модуль защиты применения темы (`theme_apply_guard.py`)
* **Путь:** `/opt/spore/settings/theme_apply_guard.py`
* **Интеграция:** вызывается внутри `apply_profile()` в `/opt/spore/settings/settings_core.py`.
* **Назначение и этапы работы:**
  1. **`lock()`:** Через `python-xlib` (`grab_pointer` с `event_mask=0` и `grab_keyboard`) блокирует клики мыши и нажатия клавиш на время перестройки темы, **оставляя курсор свободно подвижным**.
  2. **`verify_applied(expected_accent, timeout=1.0)`:** В цикле проверяет, что `~/.config/gtk-3.0/gtk.css` обновлён и процесс `xfdesktop` жив (с жёстким таймаутом `1.0 с`, исключающим вечный фриз ввода).
  3. **`touch_top_window()`:** Находит видимое верхнее окно на виртуальном экране (с учётом геометрии второго монитора, без выноса окна за пределы экрана), отправляет ему `_NET_ACTIVE_WINDOW`, синтетический клик в верхнюю полосу (`y = 10 px`) и `Expose` для принудительной перерисовки рамок `xfwm4` и GTK3.
  4. **`unlock()`:** Гарантированно снимает `ungrab_pointer` и `ungrab_keyboard` в блоке `finally:`.

---

## 2. Исправления в ядре настроек (`settings_core.py` и `bar_core.py`)

### А. Надёжный перезапуск `xfdesktop` (`_reload_gtk_selection`)
* **Проблема:** `xfdesktop --reload` не заставлял GTK3 перечитать `~/.config/gtk-3.0/gtk.css`, из-за чего цвет выделения ярлыков на рабочем столе периодически оставался старым.
* **Решение:** Заменено на `xfdesktop --quit` с ожиданием реального исчезновения PID (`pgrep -x xfdesktop` в цикле до `0.5 с`, резервный `pkill -9 -x xfdesktop`) и чистым запуском нового процесса (`start_new_session=True, close_fds=True`).
* **Безопасность сигналов:** `pkill -USR1` для `spore-alttab.py` переведён на безопасный шаблон `"[s]pore-alttab.py"`.

### Б. Анти-спам очередь и ускорение смены обоев
* **Неблокирующий `flock` (`LOCK_NB`):** В `apply_profile()` при спаме сменой обоев или зажатии ПКМ повторные вызовы не выстраиваются в очередь перезапусков, а сохраняют актуальный конфиг и завершаются.
* **Оптимизация рефреша иконок и курсоров:**
  * Перекомпиляция белого курсора (`eng.render_cursors("#ffffff")`) в режиме `standard` выполняется только при отсутствии маркера `#ffffff` в `~/.local/share/icons/spore/.last_color`.
  * Тяжёлые синхронные вызовы `sync_icons.py` и `gtk-update-icon-cache -f` убраны из горячего цикла смены обоев (заменены на `os.utime` папки темы).
* **Кэш и даунскейл 4K-обоев (`bar_core.py`):**
  * Введён кэш иконок в памяти `_PB_CACHE` в `load_pixbuf()`, защищающий панель от битых иконок в момент перезаписи SVG на диске.
  * Для расчёта HSV-палитры обоев используется `new_from_file_at_scale(..., 96, 54, False)` вместо полного обхода 4K-изображений.

---

## 3. Исправления живых превью (`spore-alttab.py` и `bar_preview.py`)

### А. Переключатель окон (`spore-alttab.py`)
* **Сохранение кэша при смене обоев:** Из `_on_theme_reload` (`SIGUSR1`) удалены `app.thumb_cache.clear()` и повторный сброс композитора `app._ensure_composite()`.
* **Поддержка свёрнутых и перезапущенных окон:**
  * В `open_switcher()` убрано обнуление `None if w.is_minimized()`, чтобы свёрнутые окна показывали последний сохранённый скриншот.
  * Добавлен резервный кэш по классу приложения `app_thumb_cache` (`_win_app_key`), чтобы после перезапуска `Thunar` с новым `XID` в `Alt+Tab` сохранялось его последнее превью.
* **Мгновенный захват и фильтр пустоты:** Добавлены `_is_blank_pixbuf()` (отсеивает пустые чёрные буферы X11) и немедленный захват при смене фокуса (`_on_active_win_changed`) и открытии окон (`window-opened`).

### Б. Превью верхней панели (`bar_preview.py` и `spore-bar.py`)
* **XComposite и фоновый захват для `Thunar`:** В `TaskPreviewManager` добавлен `composite.redirect_subwindows(..., RedirectAutomatic)`, `error_trap_push()` против ошибок `BadMatch`, подписка на `active-window-changed` / `window-opened` и фоновый таймер `_bg_snap` (`1.5 с`).
* **Очистка дочернего `xfconf-query -m` (`spore-bar.py`):** В `watch_wallpaper()` зарегистрирован `atexit.register(proc.terminate)`, чтобы при перезапусках панели в памяти не копились лишние процессы `xfconf-query`.

---

## 4. Чек-лист правил для будущих доработок
1. **Не очищать `thumb_cache` и `_PB_CACHE` при получении `SIGUSR1`:** обновлять записи только поверх новыми валидными `GdkPixbuf`.
2. **Не возвращать `sync_icons.py` и `gtk-update-icon-cache -f` в `_apply_profile_locked`:** запускать их только при ручной установке новых иконок.
3. **Любые фоновые `subprocess.Popen` в демонах (`spore-bar.py`):** привязывать к `atexit` или PID-файлам, чтобы не плодить зомби-наблюдатели `xfconf`.
