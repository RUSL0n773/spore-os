# SPORE OS — Релизы на базе SquashFS (.sfs)

## Архитектура
1. Эталонная сборка ОС (`0.0.3`, `0.1-beta`) настраивается и проверяется заранее.
2. Очистка перед упаковкой: `rm -rf /var/cache/xbps/* /etc/ssh/ssh_host_* /etc/machine-id /var/log/* /tmp/*`, удаление тестовых юзеров (оставить `/etc/skel`).
3. Сборка слепка: `mksquashfs /mnt/clean-root spore-0.0.3-x86_64.sfs -comp zstd -Xcompression-level 19 -noappend` (~1.5–1.9 ГБ, загружается в GitHub Releases, лимит 2 ГБ/файл).
4. Инсталлятор качает `versions.json`, позволяет выбрать версию, скачивает `.sfs`, разворачивает (`unsquashfs -f -d /mnt ...`), создаёт пользователя и ставит `grub` без живого `xbps-install`.
