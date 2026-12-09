# SPORE OS — Документация: Экран блокировки, Виджеты рабочего стола, Уведомления и Брендинг загрузки

> **Актуальность:** Обновлено после интеграции настроек `Spore Lock`, виджетов рабочего стола, фикса D-Bus уведомлений и хука брендинга `runit`.

---

## 1. Экран блокировки (`Spore Lock` + `page_lock.py`)

### Карта файлов
* `/opt/spore/settings/page_lock.py` — вкладка **«Экран блокировки»** в разделе *Кастомизация* (`spore-settings.py lockscreen`).
* `/opt/spore/lock/spore-lock.py` — основной процесс блокировки (`Gtk.WindowType.POPUP`, мультимониторность, `fcntl.flock` на `/tmp/spore-lock.instance.lock` против двойного запуска).
* `/opt/spore/lock/lock_backend.py` — чтение `~/.config/spore/lock.json`, выбор обоев (`sync` / `custom`), блюр `GaussianBlur(22)` и проверка пароля через `su -c true`.
* `/opt/spore/lock/lock_ui.py` — CSS-оформление (`GTK_STYLE_PROVIDER_PRIORITY_USER + 10`), прозрачное поле пароля `.lock-entry` и динамические шрифты часов (`bold`, `light`, `round`, `serif`).
* `~/.config/spore/lock.json` — конфигурация (`wallpaper_mode`, `custom_wallpaper`, `clock_style`).
* `~/.config/spore/avatar.png` и симлинк `~/.face` — квадратный аватар `256×256`, обрезаемый через `Pillow` из настроек.

### Системная защита и сон
* `/etc/X11/xorg.conf.d/10-spore-lock.conf` — блокирует обход локера через переключение консолей и убийство Xorg (`Option "DontVTSwitch" "True"`, `Option "DontZap" "True"`).
* `~/.config/autostart/spore-xss-lock.desktop` — единственный активный перехватчик сна (`xss-lock --transfer-sleep-lock -- /usr/local/bin/xflock4`). Дублирующий `xss-lock.desktop` (`dm-tool lock`) и `xfce4-screensaver.desktop` отключены (`Hidden=true`).

---

## 2. Виджеты рабочего стола (`Spore Widgets`)

### Карта файлов
* `/opt/spore/widgets/spore-widgets.py` — фоновый демон виджетов (`Gdk.WindowTypeHint.DESKTOP`, `set_keep_below(True)`) и галерея выбора `WidgetPickerWin` (`--pick`).
* `/opt/spore/widgets/clock_render.py` — Cairo-рендер циферблатов в стиле Apple (корпус `#0b0b0c`, чёрные стрелки, авто-смена день/ночь для мировых городов и живая синхронизация цвета секундной стрелки с `bar_core.get_theme()["accent_f"]`).
* `~/.config/spore/widgets.json` — сохранённый список виджетов и их координаты `(x, y)`.
* `~/.local/share/applications/spore-widgets.desktop` и `~/.config/autostart/spore-widgets.desktop` — ярлык запуска галереи и автостарт демона.

### Доступные форматы
* **Средний (`1×1`, `168×168 px`):** `clock_sq` («Часы» без цифр) и `city_sq` («Город» с кодом `АМС` и сдвигом `+0 Ч`).
* **Большой (`2×1`, `356×168 px`):** `world_wide` («Мировые часы» — 4 города в ряд: Амстердам, Москва, Токио, Нью-Йорк).

---

## 3. Система уведомлений (`spore-notifyd.py`)

* **Расположение:** `/opt/spore/viget/spore-notifyd.py`.
* **Защита от перехвата `xfce4-notifyd`:**
  * Регистрация имени `org.freedesktop.Notifications` в D-Bus с флагами `Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT | Gio.BusNameOwnerFlags.REPLACE`.
  * Системный сервис `/usr/share/dbus-1/services/org.xfce.xfce4-notifyd.Notifications.service` переименован в `.bak`, чтобы D-Bus не поднимал штатный демон XFCE.

---

## 4. Брендинг загрузки Void Linux (`runit` + `xbps` хук)

* **Изменение в `/etc/runit/1`:** строка приветствия дополнена 24-bit ANSI лаймовой подписью `/ SPORE OS by rusl0n • Fern`.
* **Автовосстановление после обновлений:**
  * `/usr/local/sbin/spore-brand-boot` — скрипт проверки и повторного патчинга `/etc/runit/1`.
  * `/etc/xbps.d/hooks/99-spore-brand.sh` — пост-транзакционный хук менеджера пакетов `xbps`.
  * Вызов `/usr/local/sbin/spore-brand-boot` продублирован в `/etc/rc.local`.
