# Установщик (`installer/`), сборка Live-ISO и системная база

## 1. Графический установщик (`/opt/spore/installer/spore-installer.py`)
* Полноэкранный интерфейс (`fullscreen()`, `#14161a` / `#7ec30b`, адаптация от `800×600` / `1024×764`), живой выбор языка (`RU/EN`), предупреждение с сигналом BIOS-спикера.
* Разметка диска (`lsblk -J`, `parted`, GPT + `ext4`, UEFI `ESP` и Legacy BIOS), выбор `swap` (`0 / 2 / 4 ГБ`), автодетектор GPU (`lspci`) с опциональным драйвером NVIDIA (`nonfree`), переключение раскладки, создание пользователя, бесшовный вход (`autologin` LightDM + `Spore Lock`), генерация локалей, `/etc/os-release`, копирование `/opt/spore` и установка `GRUB`. Поддержка `--dry-run`.

## 2. Сборка Live-ISO (`~/spore-build/`)
* Генератор Void Linux: `~/spore-build/void-mklive/mklive.sh`, скрипт сборки `~/spore-build/build-iso.sh` -> `~/spore-build/SPORE-OS-0.0.1-x86_64.iso`.
* **Важно для 5.7 GiB RAM:** сборку вести строго на диске (`-T ~/spore-build/work`), а не в `/tmp` (`tmpfs`), со сжатием `zstd`.
* **Эталонные конфиги (`skel_defaults/`):** `appearance.json`, `wallpaper.json`, `lock.json`, `fastfetch/`, `terminal/terminalrc` -> `/etc/skel`.

## 3. Локализация, обои и системные хуки Void Linux
* **Локализация (`spore_i18n.py`):** Строго `ru` и `en` (`~/.config/spore/lang.json`), функция `tr(text)` интегрирована во все модули.
* **Официальные обои (`wallpapers/official/`):** 8 оптимизированных 4K-обоев (`06-dunes.jpg` .. `13-twilight.jpg`, по умолчанию `13-twilight.jpg`) + логотип `wallpapers/wallpaper.svg`.
* **Брендинг загрузки (`runit` + `XBPS`):** Патч `/etc/runit/1` с подписью `/ SPORE OS by rusl0n • Fern`, `/usr/local/sbin/spore-brand-boot`, хук `/etc/xbps.d/hooks/99-spore-brand.sh` и автостарт `spore-xfsettingsd.desktop`.
