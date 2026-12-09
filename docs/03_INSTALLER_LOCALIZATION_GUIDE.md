# SPORE OS — Локализация инсталлера

## Добавление языков
1. Добавить файл `/opt/spore/installer/locales/<lang>.json` (например `fr.json`, `pt.json`, `it.json`) по шаблону `en.json` — инсталлер подхватит его автоматически.
2. Добавить язык в список `self.wl_langs` в `spore-installer.py` только после того, как поддержка этого языка (локали `glibc` и переводы `/opt/spore`) добавлена в саму SPORE OS.
3. Перед релизом поменять `DEV_SIMULATE_OFFLINE = True` на `False` в начале `spore-installer.py`.
