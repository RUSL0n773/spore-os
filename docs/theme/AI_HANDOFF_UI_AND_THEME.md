# SPORE OS — Техническая документация для AI-разработки (Spore Canopy & Spore Theme)

> **Назначение документа:** Контекст и архитектурная карта для будущих ИИ-ассистентов, дорабатывающих верхнюю панель (`Spore Canopy`), демон уведомлений и систему динамических тем (`spore-theme`) в Void Linux (XFCE + X11 + GTK3).

---

## 1. Карта ключевых директорий и файлов

| Путь | Назначение |
| :--- | :--- |
| `/opt/spore/viget/spore-bar.py` | Главный процесс верхней панели **Spore Canopy** (GTK3 + Cairo, высота `30px`, `_NET_WM_STRUT_PARTIAL`). |
| `/opt/spore/viget/bar_core.py` | Общие утилиты, загрузка и перекраска SVG (`load_pixbuf`), чтение акцентного цвета из `~/.config/spore/theme.json`. |
| `/opt/spore/viget/bar_taskbar.py` | Умный таскбар (`SporeTaskbar` на базе `Wnck` и `Gtk.Fixed`), drag-and-drop закреплённых приложений (`pins`), разделители зон. |
| `/opt/spore/viget/bar_preview.py` | Всплывающие карточки мини-превью окон (`TaskPreviewManager`) с живым захватом X11-окон (`Gdk.pixbuf_get_from_window`). |
| `/opt/spore/viget/icons/` | Векторные иконки панели в единой сетке `24×24` (`vol-*.svg`, `wifi-*.svg`, `bt-*.svg`, `brightness.svg`, `spore-logo.svg`). Резервные копии в `icons/bak_old/`. |
| `/opt/spore/viget/scripts/osd-ctrl.sh` | CLI-контроллер громкости (`wpctl`) и яркости (`brightnessctl`), отправляющий `SIGUSR2` в `spore-bar.py` через `/tmp/spore-osd.json`. |
| `/opt/spore/viget/scripts/bat-svg.sh` | Динамический генератор `/tmp/spore-bat.svg` (заряд, режим `Charging` с прозрачной маской молнии, низкий заряд `<20%`). |
| `/opt/spore/viget/scripts/ram-svg.sh` | Динамический генератор `/tmp/spore-ram.svg` (чип ОЗУ с заполнением в акцентном цвете обоев). |
| `/opt/spore/spore-theme/spore-theme` | Движок генерации цветовых схем, курсоров, иконок и GTK3 CSS под текущие обои. |
| `/opt/spore/settings/settings_core.py` | Ядро настроек SPORE OS (`get_app_cfg()`, `apply_profile()`). |

---

## 2. Реализованные UI/UX-механики панели (`Spore Canopy`)

### 2.1. Center Island (Динамический центральный остров)
* **Содержимое в покое:** Дата (`date-lbl`), акцентный разделитель, часы (`time-lbl`) и индикаторы приватности (**Privacy Dots**).
* **Плавный переход в режим OSD (звук / яркость):**
  * Используется `Gtk.Stack` с `set_hhomogeneous(True)` и промежуточной пустой страницей `"blank"` (`CROSSFADE` `110 мс`, пауза `95–115 мс`). Это полностью исключает наложение текста часов на шкалу звука и скачки ширины острова.
  * **Прогресс-бар OSD:** Реализован на лёгком `Gtk.DrawingArea` (`154×6 px`) с рендером через **Cairo** (`_draw_osd_bar`, интерполяция каждые `12 мс` через `_tick_osd_bar`), а не через тяжёлый `Gtk.ProgressBar`.
  * **Приглушение дубля:** На время показа шкалы звука правая пилюля `vol` в трее получает класс `.pill-dim` (`opacity: 0.28`) без скрытия (`hide()`), чтобы соседние иконки трея не сдвигались.
* **Аппаратные слушатели (Hardware Listeners):**
  * Яркость: `Gio.FileMonitor` (ядерный `inotify`) на `/sys/class/backlight/*/brightness`.
  * Звук: фоновый поток `pactl subscribe` (реакция на события `on sink`) + защита от дублей с `SIGUSR2` (`_last_osd_sig_ts`) и debounce `140 мс` для `update_fast()`, чтобы зажатие клавиш громкости/яркости работало без лагов.
* **Privacy Dots (индикаторы микрофона и камеры):**
  * В правой части острова размещены два `Gtk.Revealer` (`CROSSFADE`, `260 мс`):
    * `.priv-dot-mic` (`#ff453a`, красный круг `7×7 px`) — загорается при активных потоках записи в `pactl list short source-outputs`.
    * `.priv-dot-cam` (`#30d158`, зелёный круг `7×7 px`) — загорается при открытии `/dev/video*` любым процессом (`/proc/[0-9]*/fd`).

### 2.2. Левая зона: Кнопка «Пуск» и Таскбар (`bar_taskbar.py`)
* **Разделители зон:**
  1. Между кнопкой «Пуск» и закреплёнными приложениями: сплошная вертикальная линия во всю высоту панели (`1.5×30 px`) в цвете рамки панели (`rgba(r, g, b, 0.55)`).
  2. Между закреплёнными приложениями (`self.pins`) и временными открытыми окнами (`extra`): вертикальная риска `2×16 px` в **комплементарном цвете** (`Hue + 0.5` через `colorsys.rgb_to_hls`), вычисляемом автоматически от текущего акцента обоев.
* **Граница перетаскивания:** Перетаскивание и сортировка ограничены зоной закреплённых ярлыков (`self.pinned_end_x`).

### 2.3. Мини-превью окон (`bar_preview.py`)
* Окно `Gtk.WindowType.POPUP` с включённой RGBA-прозрачностью (`set_app_paintable(True)` + `get_rgba_visual()`).
* **Адаптивная рамка без чёрных полос:** Размер контейнера `tf` подстраивается под пропорции снятого скриншота `shot.get_width() × shot.get_height()`. Для свёрнутых окон без кэшированного скриншота показывается чистая карточка (`176×98 px`) с иконкой приложения по центру без лишних текстовых бейджей.
* При наведении на карточку включается `.prev-win-card-hover` и курсор `Gdk.CursorType.HAND2`.

### 2.4. Единый дизайн-код иконок и типографики
* **Сетка иконок трея:** Все статические и динамические SVG приведены к единому оптическому полю `y: 5.4..18.6` внутри `viewBox="0 0 24 24"`, рендерятся строго в `16×16 px`.
  * Контурные иконки (`vol-*`, `bat-svg.sh`, `ram-svg.sh`): `stroke-width="2.1..2.35"`, внутренняя полупрозрачная заливка `fill-opacity="0.16"`.
  * Молния зарядки в `bat-svg.sh` использует `<mask id="bolt-cut">` для создания прозрачного разрыва рамки слева и справа от белой молнии без чёрной обводки.
* **Типографика:** `IBM Plex Sans` (`12px`, `font-weight: 500` для панели и трея, `600` для часов), принудительно отключён системный `text-shadow: none; -gtk-icon-shadow: none;`.

---

## 3. Архитектура темы (`spore-theme`) и решённые проблемы

### 3.1. Синхронизация темы GTK3 для Thunar и рабочего стола
* **Суть проблемы (исправлено):** В `xsettings` активна тема `/Net/ThemeName = spore-a`. Ранее `spore-theme` при смене обоев обновлял только `~/.config/gtk-3.0/gtk.css`, но не обновлял `~/.local/share/themes/spore-a/gtk-3.0/gtk.css`, из-за чего в файловом менеджере **Thunar** (`ExoIconView`) сохранялся старый цвет выделения.
* **Как работает сейчас:**
  1. Функция `render_gtk_css()` в `/opt/spore/spore-theme/spore-theme` записывает актуальный блок `/* SPORE-THEME-START */ ... /* SPORE-THEME-END */` одновременно в `~/.config/gtk-3.0/gtk.css` **и** в `~/.local/share/themes/spore-a/gtk-3.0/gtk.css` (с префиксом `@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained-dark.css");`).
  2. Включает слитные селекторы резинового выделения (`ExoIconView.view.rubberband`, `XfdesktopIconView.view.rubberband`) и высокоспецифичные селекторы выделения для `Thunar`.
  3. После записи автоматически дёргает `xfconf-query -c xsettings -p /Net/ThemeName` (`Adwaita-dark` -> `spore-a`), чтобы `xfsettingsd` и запущенные GTK3-окна мгновенно применили новый цвет без перезапуска сессии.

### 3.2. Важные правила для будущих правок (Anti-Footguns)
1. **Генерация SVG через Python:** Никогда не вставляй SVG-файлы через `cat << EOF` с риском обрезания атрибута `xmlns`. Всегда формируй заголовок программно: `ns = "http://" + "www.w3.org/2000/svg"`.
2. **Порядок `show_all()` в `spore-bar.py`:** После вызова `win.show_all()` обязательно фиксировать видимую страницу центрального стека: `win.c_stack.set_visible_child_name("clock")`, иначе `Gtk.Stack` покажет все страницы сразу.
3. **Скриншотер и раскладка:** `Print` / `Shift+Print` привязаны к `flameshot gui` (кнопки панели сброшены к дефолту, чтобы отображалась кнопка «Копировать» в буфер обмена). При диагностике горячих клавиш через `xev` учитывать, что `state 0x2000` означает активную русскую раскладку (`Group 2`).
4. **Перезапуск панели после правок:**
   ```bash
   kill \$(pgrep -f "[s]pore-bar.py") 2>/dev/null || true
   sleep 0.2
   nohup python3 /opt/spore/viget/spore-bar.py >/dev/null 2>&1 &
   ```

---

## 4. Система уведомлений (`spore-notifyd.py`)

* **Расположение:** `/opt/spore/viget/spore-notifyd.py` (запускается автоматически в пользовательской сессии вместо стандартного `xfce4-notifyd`).
* **Протокол:** Реализует стандартную спецификацию **Freedesktop Desktop Notifications (`org.freedesktop.Notifications`)** поверх D-Bus (`Notify`, `CloseNotification`, `GetCapabilities`, `GetServerInformation`, сигналы `NotificationClosed` и `ActionInvoked`).
* **Визуал и поведение карточек:**
  * Стек всплывающих карточек в правом верхнем углу экрана с отступом ниже верхней панели (`y >= 38px`).
  * Динамическая подстройка рамки и акцентов под текущий цвет обоев из `~/.config/spore/theme.json`.
  * Поддержка иконок приложений (`app_icon`, `image-data` / `image-path` из hints D-Bus), интерактивных кнопок действий (`actions`), закрытия по клику и авто-скрытия по таймеру (`expire_timeout`).
  * При включении системного OSD (громкость/яркость) стандартные системные уведомления `xfce4-power-manager` отключены через `xfconf-query` (`/xfce4-power-manager/show-brightness-popup = false`), чтобы не дублировать индикацию.

---

## 5. Приложение настроек и управление профилями (`/opt/spore/settings/`)

* **Ключевые файлы:**
  * `/opt/spore/settings/settings_core.py` — загрузка/сохранение конфигурации (`get_app_cfg()`, `save_app_cfg()`), применение профилей (`apply_profile()`), автогенерация акцента из обоев.
  * `/opt/spore/settings/spore-settings.py` (или GUI-модули в `settings/`) — графический центр управления темой, обоями, элементами панели (`bar-config.json`), шрифтами и курсорами.
* **Пайплайн смены обоев и акцента:**
  1. Пользователь выбирает обои или цвет в настройках (либо срабатывает авто-подбор цвета).
  2. `settings_core.py` обновляет `~/.config/spore/theme.json` и вызывает `/opt/spore/spore-theme/spore-theme`.
  3. `spore-theme` перерисовывает SVG-иконки папок, кастомные курсоры, обновляет оба GTK3 CSS-файла (`~/.config/gtk-3.0/gtk.css` и `~/.local/share/themes/spore-a/gtk-3.0/gtk.css`) и дёргает `xfsettingsd` для мгновенного обновления всех открытых окон.
  4. `SporeBar` (`watch_wallpaper` в `spore-bar.py`) отслеживает изменение `~/.config/spore/theme.json` / обоев и на лету перерисовывает CSS панели (`apply_css`), комплементарный разделитель таскбара и шкалу RAM.

---

## 6. Чек-лист быстрой проверки после любых правок

1. **Синтаксис Python:**
   ```bash
   python3 -m py_compile /opt/spore/viget/*.py /opt/spore/spore-theme/spore-theme
   ```
2. **Проверка работы OSD из терминала:**
   ```bash
   /opt/spore/viget/scripts/osd-ctrl.sh vol-up
   /opt/spore/viget/scripts/osd-ctrl.sh bri-up
   ```
3. **Проверка рендера динамических иконок трея:**
   ```bash
   /opt/spore/viget/scripts/bat-svg.sh && /opt/spore/viget/scripts/ram-svg.sh
   ```
4. **Перезапуск панели без дублирования процессов:**
   ```bash
   kill \$(pgrep -f "[s]pore-bar.py") 2>/dev/null || true
   sleep 0.2
   nohup python3 /opt/spore/viget/spore-bar.py >/dev/null 2>&1 &
   ```
