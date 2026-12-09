# SPORE OS v0.0.1 ALPHA — Инсталлятор и сборка Live-ISO

## 1. Что сделано и исправлено
1. **Инсталлятор (`/opt/spore/installer/spore-installer.py`):**
   - Строгий статичный логотип SPORE OS из 3 сфер + жёлтый бейдж `ALPHA`.
   - Полноэкранный чёрный экран предупреждения после выбора языка с резким 2-секундным писком BIOS-спикера и подтверждением исключительно клавишей `Enter`.
   - Автоопределение GPU (`lspci`), опциональная установка проприетарного драйвера NVIDIA (`nonfree`), выбор переключения раскладки (`Alt+Shift`, `Ctrl+Shift`, `Super+Space`) и размера `swap`-файла (`0 / 2 / 4 ГБ`).
   - Адаптивный интерфейс для экранов с низким разрешением (`800×600` в QEMU) и фокус по умолчанию на кнопках «Далее / Установить».
   - Исправлено копирование `overlayfs` через `rsync -aH` (с исключением `/live/*`, `/bootmnt/*`, `/overlay/*` и обработкой кодов `0, 23, 24`), настройка группы `autologin` для LightDM, генерация локалей (`ru_RU.UTF-8` / `en_US.UTF-8`), запись `/etc/os-release` и установка `GRUB` (UEFI и BIOS).

2. **Скрипт сборки Live-ISO (`~/spore-build/build-iso.sh`):**
   - Упаковывает `/opt/spore` в `/opt/spore` с автоматической заменой всех путей.
   - Включает `dbus`, `NetworkManager`, `lightdm` (автологин `anon` через группу `autologin`), `picom`, разрешение `1280×800`, обёртки `wpctl` (лимит 100%) и `xfce4-terminal` (`104×28`), авто-починку `spore_self_heal.py` и автозапуск установщика в Live-сессии.
   - Использует быстрое сжатие `zstd` и сборку на диске (`-T ~/spore-build/work`) для экономии ОЗУ.

---

## 2. Как пересобрать актуальный ISO и проверить в QEMU

### Пересборка образа (занимает ~1–2 минуты из локального кэша):
```bash
~/spore-build/build-iso.sh
```
Готовый образ появится по пути: `~/spore-build/SPORE-OS-0.0.1-x86_64.iso`.

### Запуск теста в QEMU (1.5 ГБ ОЗУ под 5.7 ГБ RAM ноутбука):
```bash
qemu-img create -f qcow2 ~/spore-build/test-disk.qcow2 15G
qemu-system-x86_64 \
  -enable-kvm \
  -cpu host \
  -m 1536M \
  -smp 4 \
  -vga virtio \
  -display gtk \
  -audiodev pa,id=snd0 -device intel-hda -device hda-duplex,audiodev=snd0 \
  -drive file=~/spore-build/test-disk.qcow2,format=qcow2,if=virtio \
  -cdrom ~/spore-build/SPORE-OS-0.0.1-x86_64.iso \
  -boot d
```

### Проверка загрузки уже установленной системы с виртуального диска (без ISO):
```bash
qemu-system-x86_64 \
  -enable-kvm \
  -cpu host \
  -m 1536M \
  -smp 4 \
  -vga virtio \
  -display gtk \
  -audiodev pa,id=snd0 -device intel-hda -device hda-duplex,audiodev=snd0 \
  -drive file=~/spore-build/test-disk.qcow2,format=qcow2,if=virtio
```
