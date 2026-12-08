# SPORE OS v0.0.1 — Handoff: Локализация (RU/EN), Установщик, Уведомления и Сборка Live-ISO

> **Назначение документа:** Полная передача контекста для продолжения работы в новом чате без потери прогресса. Описывает всё, что сделано для релиза **SPORE OS v0.0.1**, текущее состояние файлов и точный план сборки Live-ISO через `void-mklive`.

---

## 1. Системное окружение и рабочие директории
* **ОС и железо:** Void Linux (`x86_64`, ядро `6.18.65_1`), XFCE4 + X11 + `picom`, Python 3.14 + GTK3 (`PyGObject`), 5.7 GiB RAM (свободно ~2 GiB при запущенном браузере, поэтому сборку ISO вести строго на диске, а не в `/tmp` `tmpfs`), 697 GiB свободно на `/`.
* **Проект SPORE OS:** `/opt/spore/`
* **Инструменты сборки ISO (уже установлены и скачаны):**
  * Пакеты: `qemu`, `squashfs-tools`, `xorriso`, `edk2-ovmf`, `dosfstools`, `parted`, `gptfdisk` — **установлены**.
  * Генератор образов Void Linux: `~/spore-build/void-mklive/` (`mklive.sh`) — **скачан и распакован**.

---

## 2. Что уже реализовано и работает

### А. Единая локализация (`RU` / `EN` без лишних языков)
* **Модуль:** `/opt/spore/spore_i18n.py`
  * Хранит выбор пользователя в `~/.config/spore/lang.json` (`{"lang": "ru"}` или `{"lang": "en"}`). Любые другие языки принудительно сводятся к `en`.
  * Предоставляет `get_lang()`, `set_lang(lang)`, `apply_system_locale()` и функцию перевода `tr(text)` (словарь `RU_TO_EN`).
* **Интеграция в приложения:**
  * Переведены и скомпилированы: `spore-lock.py`, `bar_popups.py`, `bar_preview.py`, `bar_start.py`, `spore-settings.py`, `page_sys.py`, `page_bar.py`, `page_wall.py`, `page_themes.py`, `page_lock.py`, `page_ui_mode.py`, `page_look.py`, `page_wm.py`, `spore-display.py`, `spore-widgets.py`.
  * В раздел **Система (`page_sys.py`)** добавлен переключатель **Русский / English**, который сохраняет `lang.json` и безопасно перезапускает панель и настройки через `start_new_session=True`.

### Б. Графический установщик SPORE OS v0.0.1
* **Файл:** `/opt/spore/installer/spore-installer.py`
* **Особенности:**
  * Полноэкранный интерфейс (`fullscreen()`), тёмный стиль SPORE OS (`#14161a` / `#7ec30b`).
  * Минимальное поддерживаемое разрешение: **`1024×764`** (если экран меньше — показывается предупреждающий баннер о возможной нестабильной работе).
  * 5 шагов:
    1. Выбор языка (`Русский` / `English`) с живым переключением UI.
    2. Выбор целевого диска (`lsblk -J`) с предупреждением об очистке (`GPT + ext4`, поддержка UEFI `ESP` и Legacy BIOS).
    3. Создание пользователя (Имя, Логин, Пароль, Hostname, Часовой пояс, галочка бесшовного входа со `Spore Lock`).
    4. Установка в `/mnt` (`parted`, `mkfs`, `rsync`, генерация `ru_RU.UTF-8` / `en_US.UTF-8`, `useradd`, копирование `/opt/spore` в `/home/<user>/spore`, запись `~/.config/spore/lang.json`, `grub-install` + `grub-mkconfig`).
    5. Завершение и перезагрузка.
  * Поддерживает безопасный флаг `--dry-run` (автоматически включается, если запуск не от `root`).

### В. Утилита дисплея с таймером отката
* **Файл:** `/opt/spore/settings/spore-display.py` (кнопка запуска добавлена в `page_sys.py` -> *Дисплей и разрешение*).
* **Функционал:** Считывает режимы из `xrandr`, отсекает режимы ниже `800×600`, автоматически генерирует через `cvt` + `--newmode` популярные ноутбучные разрешения (`1366×768`, `1280×720`, `1600×900`, `1024×768`, `800×600`) и открывает диалог подтверждения с обратным отсчётом **12 секунд** до отката.

### Г. Официальные 4K-обои, эталонные конфиги, Alt+Tab и уведомления
* **Официальные обои:** `/opt/spore/wallpapers/official/` — старые SVG-заглушки (`02..05.svg`) удалены. Оставлены фирменный логотип `/opt/spore/wallpapers/wallpaper.svg` и 8 оптимизированных 4K-обоев (`06-dunes.jpg` .. `13-twilight.jpg`). Обоями по умолчанию для стандартной темы назначены **`13-twilight.jpg`** (*Twilight*).
* **Эталонные конфиги для новых пользователей:** `/opt/spore/skel_defaults/` (`appearance.json`, `wallpaper.json`, `lock.json` с путями `/opt/spore/...`).
* **Переключатель окон (`spore-alttab.py`):** Убран выбор окна по наведению мыши (`enter-notify-event`) — выбор происходит только по клику или с клавиатуры.
* **Уведомления (`spore-notifyd.py`):** Закреплены через `~/.local/share/dbus-1/services/org.freedesktop.Notifications.service` и `~/.config/autostart/spore-notifyd.desktop`.

---

## 3. Текущие нюансы, на которые обратить внимание перед сборкой ISO
1. **Иконки и обои рабочего стола (`xfce4-desktop`):**
   * В `xfconf` (`xfce4-desktop`) рабочий ключ обоев — `/backdrop/screen0/monitoreDP/workspace0/last-image` с `/backdrop/screen0/monitoreDP/workspace0/image-style = 5`.
   * Для отображения иконок на рабочем столе должно быть `/desktop-icons/style = 2`.
   * В `settings_core.py` в `_reload_gtk_selection()` убедиться, что не нарушена логика запуска `xfdesktop` (`start_new_session=True, close_fds=True`) и не затираются настройки `xfce4-desktop`.
2. **Универсальные пути для Live-ISO:**
   * В скриптах внутри `/opt/spore/` сейчас местами прописаны жёсткие пути `/opt/spore/...`.
   * При упаковке в Live-ISO (`/opt/spore`) скрипт сборки должен либо:
     * заменить `/opt/spore` на `/opt/spore` во временной копии при сборке `includedir`,
     * **и** создать симлинк `/etc/skel/spore -> /opt/spore` (или копировать в `/home/<user>/spore` в `spore-installer.py`, что уже предусмотрено в коде установщика!).

---

## 4. План следующих шагов (для нового чата)
1. **Проверить отображение иконок на рабочем столе** (`/desktop-icons/style = 2`) и синхронизацию цвета папок с `Thunar`.
2. **Создать скрипт сборки Live-ISO `~/spore-build/build-iso.sh`** на базе `~/spore-build/void-mklive/mklive.sh`:
   * Временную директорию сборки (`-T ~/spore-build/work`) разместить на диске, чтобы не забивать RAM (`/tmp`).
   * Включить пакеты: `base-system xorg-minimal xf86-video-amdgpu xf86-video-intel xf86-video-nouveau xf86-video-vesa xfwm4 xfdesktop xfce4-session xfce4-settings Thunar tumbler thunar-volman gvfs xfce4-terminal picom lightdm lightdm-gtk-greeter python3-gobject python3-xlib python3-Pillow python3-psutil cairo pango pipewire wireplumber pavucontrol NetworkManager network-manager-applet bluez firefox feh xss-lock xdotool xprop xsetroot xcursorgen librsvg font-ibm-plex-ttf grub-x86_64-efi grub parted dosfstools rsync os-prober`.
   * Положить в `includedir`:
     * `/opt/spore` (копия `/opt/spore` с заменой путей `/opt/spore` -> `/opt/spore` и добавлением `/opt/spore` в `PYTHONPATH`).
     * `/etc/skel/.config/spore/` (из `skel_defaults`), `/etc/skel/.local/share/dbus-1/services/org.freedesktop.Notifications.service`, `/etc/skel/.config/autostart/` (панель, виджеты, уведомления, `xss-lock`), `/etc/skel/Desktop/Install-SPORE-OS.desktop` (запуск `sudo python3 /opt/spore/installer/spore-installer.py`).
     * Автологин Live-сессии в `/etc/lightdm/lightdm.conf` (`autologin-user=anon`).
3. **Протестировать сборку `SPORE-OS-0.0.1-x86_64.iso` в `QEMU`:**
   * Создать тестовый диск `qemu-img create -f qcow2 ~/spore-build/test-disk.qcow2 15G`.
   * Запустить `qemu-system-x86_64 -enable-kvm -m 1536M -cdrom ~/spore-build/SPORE-OS-0.0.1-x86_64.iso -hda ~/spore-build/test-disk.qcow2 -boot d` и пройти установку на `RU` и `EN`.
