# SPORE OS — Полное техническое руководство по окружению, панели, темам и настройкам

## 1. Общий стек и среда разработки
- **Базовая ОС и окружение:** Void Linux + XFCE4 + X11 (композитор `picom` со скруглениями и прозрачностью).
- **Основной язык и GUI-фреймворк:** Python 3.14 + PyGObject (`Gtk 3.0`, `Gdk 3.0`, `Gio`, `GLib`, `Wnck 3.0`, `Cairo`, `GdkPixbuf`).
- **Системные утилиты под капотом:**
  - `xfconf-query` — чтение и запись настроек XFCE (`xfce4-desktop`, `xsettings`).
  - `xprop` / `xsetroot` — резервирование места верхней панели (`_NET_WM_STRUT_PARTIAL`) и обновление корневого указателя X11.
  - `rsvg-convert` + `xcursorgen` — компиляция векторных SVG-курсоров в бинарные X11-курсоры.
  - `wpctl` — управление громкостью звука (PipeWire / WirePlumber).
  - `pavucontrol`, `nm-connection-editor`, `xfce4-power-manager-settings` (встраивание через `Gtk.Socket`).

---

## 2. Карта директорий и файлов проекта (`/opt/spore/`)

### А. Верхняя панель (`/opt/spore/viget/`)

| Файл | Назначение |
| :--- | :--- |
| `spore-bar.py` | Главное окно панели (`Gtk.WindowType.DOCK`, высота `30px`), CSS-движок, центральный вырез-чёлка (`.center-island` / `.center-flat`), конструктор правого трея (`sync_tray_layout`), слушатель смены обоев (`xfconf-query -m`) и сигнала `SIGUSR1`. |
| `bar_core.py` | Загрузка `GdkPixbuf`, парсинг `.desktop`, автоопределение браузера по умолчанию (`resolve_default_browser`), вычисление живой палитры с обоев (`get_theme` через 24-сегментную HSV-гистограмму). |
| `bar_taskbar.py` | Таскбар на `Gtk.Fixed` + `Wnck.Screen` + `Cairo`: анимация 60 FPS, перетягивание иконок с магнитной фиксацией и сохранением в `pinned.json`, превью окон. |
| `bar_start.py` | Контент меню «Пуск» (`StartMenuContent`): поиск приложений, встроенный калькулятор (`safe_calc`), плитки закреплённых программ, векторные иконки `Cairo` (`make_cairo_icon`) и кнопки питания. |
| `bar_popups.py` | Всплывающие карточки (`create_floating_card`): меню Пуск (`open_start_menu`), звук (`open_vol_popup`), Wi-Fi (`open_wifi_popup`), календарь (`Gtk.Calendar`). |
| `bar-config.json` | Единый конфиг панели (симлинк `~/.config/spore/bar-config.json`). |
| `pinned.json` | Список закреплённых в таскбаре приложений. |
| `scripts/` | Shell/Python-скрипты метрик (`sysinfo.sh`, `vol-icon.sh`, `bt-icon.sh`, `wifi-icon.sh`, `ram-svg.sh`, `bat-svg.sh`, `toggle-bt.sh`, `toggle-desktop.sh`, `wifi-menu.py`). |
| `icons/` | Векторные SVG-иконки панели и логотип `spore-logo.svg`. |

### Б. Центр настроек (`/opt/spore/settings/`)

| Файл | Назначение |
| :--- | :--- |
| `spore-settings.py` | Главное окно настроек (`920×620`, тёмно-графитовый UI `#181a1e` / `#22252b`) с левым сайдбаром и `Gtk.Stack`. Принимает аргумент вкладки (`bar`, `look`, `wall`, `net`, `pwr`, `sys`). |
| `settings_core.py` | Логика сохранения конфигов (`~/.config/spore/appearance.json`, `wallpaper_schedule.json`), применение профилей оформления (`apply_profile`), глобальная смена курсора (`apply_cursor_theme`) и обоев (`set_wallpaper_now`). |
| `page_bar.py` | Вкладка **«Панель»**: тумблер центрального островка, слайдер прозрачности стекла, оттенок подложки, режим акцента и **конструктор правого трея** (порядок `↑`/`↓`, показ цифр `123`, скрытие виджета). |
| `page_look.py` | Вкладки **«Оформление»** (мини-превью, переключатель 3 режимов, кнопка **«Применить»**) и **«Обои»** (быстрый выбор файла + расписание День/Ночь). |
| `page_sys.py` | Вкладки **«Звук и сеть»**, **«Питание»** (встраивание `xfce4-power-manager-settings` через `Gtk.Socket`) и **«Система»** (характеристики ПК + утилиты XFCE). |
| `wall_scheduler.py` | Фоновый демон автосмены дневных и ночных обоев по времени (проверка каждые 25 сек). |

### В. Темы, курсоры и документация
- `/opt/spore/spore-theme/spore-theme` и `derive.py` — генератор палитр, SVG-папок (`~/.local/share/icons/spore/scalable/places/`), GTK3 CSS (`~/.config/gtk-3.0/gtk.css`) и X11-курсоров (`~/.local/share/icons/spore/cursors/`).
- `/opt/spore/full cursor/` — SVG-исходники и `.cursor`-конфиги фирменного курсора SPORE (`cursor.svg` с тёмной сердцевиной `#111111` и белой обводкой `#ffffff`, которую перекрашивает `recolor_cursor_svg`).
- `/opt/spore/themes/*.json` — готовые пресеты (`void-green`, `spore-lime`, `blue`, `orange`, `purple`).
- `/opt/spore/docs/` — структурированная база знаний по всем подсистемам.

---

## 3. История исследований, найденные баги и архитектурные решения

1. **Проблема усреднения цвета обоев в болотно-зелёный (`bar_core.py`):**
   - *Причина:* простое среднее арифметическое RGB по всем пикселям обоев смешивало синее небо и тёплые блики в серо-зелёный `#62af85`.
   - *Решение:* переход на 24-сегментную HSV-гистограмму (`colorsys.rgb_to_hsv`) с выбором бакета с максимальной суммарной насыщенностью.
2. **Конфликт CLI `spore-theme` с белым курсором и обоями в «Едином стандарте»:**
   - *Причина:* вызов `spore-theme folders custom <hex>` внутри запускал `apply_and_save()`, которая перезаписывала курсор цветом из `theme.json` и затирала обои пользователя дефолтным SVG. Кроме того, `derive_theme()` в `derive.py` принимает 3 аргумента и возвращает кортеж `(derived_dict, ...)`.
   - *Решение:* в `settings_core.py` импортируем `spore-theme` как Python-модуль (`importlib`) и вызываем по шагам: `derive_theme(acc, "custom", acc)` -> распаковка кортежа -> `render_icons(...)` -> `render_gtk_css(acc)` + перезапуск `xfdesktop` -> `render_cursors("#ffffff")` последним шагом.
3. **Кэширование курсора в X11 и `xfwm4`:**
   - *Причина:* простая запись в `xfconf` не обновляла курсор на рабочем столе и в уже открытых окнах.
   - *Решение (`apply_cursor_theme`):* запись `Inherits=spore` в `~/.icons/default/index.theme`, двойное переключение `Adwaita` -> `spore` в `xsettings`, отправка `SIGHUP` в `xfsettingsd` и `xsetroot -cursor_name left_ptr`.
4. **Бесконечный цикл `SIGUSR1` при автосинхронизации обоев:**
   - *Причина:* `reload_theme()` вызывала `apply_profile()`, которая сохраняла `bar-config.json` и снова отправляла `SIGUSR1` в `spore-bar.py`.
   - *Решение:* разделение на чистый `reload_theme()` (только перерисовка панели) и `_on_wall_changed()`, вызывающий `apply_profile(..., notify_bar=False)` в фоновом потоке.
5. **Центральный островок (чёлка в стиле MacBook Notch / Atoll) и фиксация часов:**
   - *Причина:* при переключении стиля чёлки и смене цифр часы делали микросдвиги по вертикали и горизонтали; GTK3 не поддерживает CSS-свойство `font-variant-numeric`.
   - *Решение:* одинаковая геометрия (`min-height: 30px; padding: 0px 18px; margin: 0px;`) для `.center-island` (`#060709`, `border-radius: 0px 0px 12px 12px`, `border: none`) и `.center-flat`, а также `font-feature-settings: "tnum";` для моноширинных цифр.

---

## 4. Подсистема светлой, тёмной и автоматической темы (`ui_mode`)

### Архитектура переключения
- **Конфигурация (`~/.config/spore/appearance.json`):**
  - `ui_theme`: `"dark"` | `"light"` | `"auto"`.
  - `ui_sync_wall`: `bool` — синхронизация времени смены темы с расписанием обоев (`wallpaper_schedule.json`).
  - `ui_day_time` / `ui_night_time`: `"08:00"` / `"20:00"` — ручное расписание при отключённой синхронизации.
- **Единый резолвер (`resolve_effective_ui_theme()` в `settings_core.py`):**
  - Вычисляет активный вариант (`"light"` или `"dark"`) с учётом текущего времени и переходов через полночь.
  - Используется синхронно в `wm_theme_engine.py`, `spore-settings.py`, `spore-bar.py` и фоновом планировщике `wall_scheduler.py`.

### Решённые проблемы рендеринга
1. **Перекраска шапок `xfwm4` (`wm_theme_engine.py`):**
   - Перекрашиваются не только кнопки (`close`, `hide`, `maximize`), но и все тайлы заголовка (`title-1..5-*.png`, `top-left-*.png`, `top-right-*.png`) с сохранением альфа-канала скругления, а также `active_text_color` и `inactive_text_color` в `themerc`.
2. **GTK3-окна, Thunar и Терминал (`apply_ui_variant` в `settings_core.py`):**
   - Пользовательский оверлей `~/.config/gtk-3.0/gtk.css` сохраняет акцентный блок `SPORE-THEME` в обоих режимах и добавляет поверхностные стили (`SPORE-LIGHT-SURFACE` / `SPORE-DARK-SURFACE`) для `.view`, `.sidebar`, `entry`, `:backdrop` и меню `xfce4-terminal`.
   - Булевый флаг `/Gtk/ApplicationPreferDarkTheme` передаётся в `xfconf-query` строго в нижнем регистре (`"true"` / `"false"`).
3. **Автоматический режим (`page_ui_mode.py` + `wall_scheduler.py`):**
   - Третья карточка **«Авто»** запускает фоновый демон `wall_scheduler.py`, который каждые 15 секунд проверяет слот времени и при смене режима вызывает `apply_ui_variant()` + отправляет `SIGUSR1` в `spore-bar.py`.
