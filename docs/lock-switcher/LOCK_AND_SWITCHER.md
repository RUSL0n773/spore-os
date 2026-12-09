# Экран блокировки (`lock/`) и переключатель окон (`switcher/`)

## 1. Экран блокировки Spore Lock (`/opt/spore/lock/`)
* **`spore-lock.py`** — полноэкранный мультимониторный локер (`Gtk.WindowType.POPUP`, защита от двойного запуска через `fcntl.flock` на `/tmp/spore-lock.instance.lock`).
* **`lock_backend.py` & `lock_ui.py`** — чтение `~/.config/spore/lock.json`, выбор обоев (`sync` / `custom`), блюр `GaussianBlur(22)`, проверка пароля через `su -c true`, аватар `256×256` (`~/.config/spore/avatar.png` -> `~/.face`) и 4 стиля шрифта часов (`bold`, `light`, `round`, `serif`).
* **Системная защита:** `/etc/X11/xorg.conf.d/10-spore-lock.conf` (`DontVTSwitch`, `DontZap`) и `~/.config/autostart/spore-xss-lock.desktop` (`xss-lock --transfer-sleep-lock -- /usr/local/bin/xflock4`).

## 2. Кастомный переключатель окон Alt+Tab (`/opt/spore/switcher/`)
* **`spore-alttab.py`** — прямой перехват `Alt + Tab` и `Alt + Shift + Tab` через `python-xlib` (`XGrabKey` + `grab_keyboard`) без задержек `xfsettingsd`, история MRU (`Wnck`), фоновый захват превью через `XComposite` (`1.5 с`), поддержка свёрнутых окон, кэш по классу приложения (`app_thumb_cache`), фильтр пустых буферов `_is_blank_pixbuf()` и выбор только клавиатурой или кликом мыши.
