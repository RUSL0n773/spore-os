# SPORE Canopy (`viget/`) — Верхняя панель и уведомления

## 1. Структура файлов (`/opt/spore/viget/`)
* **`spore-bar.py`** — главное окно панели (`Gtk.WindowType.DOCK`, высота `30px`, `_NET_WM_STRUT_PARTIAL`). Всегда тёмная тема; подписка на `size-changed` и `monitors-changed`.
* **`bar_core.py`** — загрузка `GdkPixbuf` с кэшем `_PB_CACHE`, определение браузера, вычисление палитры обоев (`get_theme()`, 24-сегментная HSV-гистограмма на даунскейле `96×54`).
* **`bar_taskbar.py`** — таскбар на `Wnck.Screen` + `Gtk.Fixed` + `Cairo`: группировка окон, перетаскивание пинов (`pinned.json`), сон анимации в покое (`~0.4% CPU`), комплементарный разделитель (`Hue + 0.5`).
* **`bar_preview.py`** — карточки мини-превью окон (`XComposite`, фоновый захват каждые `1.5 с`).
* **`bar_start.py`** — меню «Пуск»: поиск, калькулятор (`safe_calc`), сетка пинов (`2×3`), последние файлы (`Gtk.RecentManager`), кнопки питания (`34×34 px`) и Drag & Drop на рабочий стол (`Gtk.EventBox`).
* **`bar_popups.py`** — поповеры Календаря под часами, звука, Wi-Fi, Bluetooth и батареи.
* **`spore-notifyd.py`** — нативный D-Bus демон уведомлений (`org.freedesktop.Notifications` с `ALLOW_REPLACEMENT | REPLACE`).
* **`scripts/`** — `audio-menu.py` (`pw-dump` + `wpctl`), `osd-ctrl.sh` (`/tmp/spore-osd.json` + `SIGUSR2`), `bat-svg.sh`, `ram-svg.sh`, `wifi-menu.py`, `bt-menu.py`, `sysinfo.sh`.

## 2. Центральный остров и IPC-сигналы
* **Состояние покоя:** Дата + разделитель + часы (`tnum`) + **Privacy Dots** (`#ff453a` микрофон, `#30d158` камера `/dev/video*`).
* **OSD-режим:** `Gtk.Stack` с пустой страницей `"blank"` (`CROSSFADE 110 мс`) и шкалой на `Cairo` (`154×6 px`); приглушение дубля громкости через `.pill-dim`.
* **Слушатели:** `Gio.FileMonitor` на `/sys/class/backlight/*/brightness` и `pw-mon -N` для звука.
* **Сигналы:** `SIGUSR1` (перечитать тему/обои), `SIGUSR2` (показать OSD).
