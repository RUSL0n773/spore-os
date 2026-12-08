# Движок темизации, иконки, эмблемы и курсоры

## 1. Генератор тем (`/opt/spore/spore-theme/`)
* **`spore-theme` и `derive.py`:** `derive_theme(accent, mode, accent)` вычисляет палитру по 24-сегментной HSV-гистограмме обоев, перекрашивает SVG-папки (`~/.local/share/icons/spore/scalable/places/`), пишет CSS-блок (`/* SPORE-THEME-START */`) одновременно в `~/.config/gtk-3.0/gtk.css` и `~/.local/share/themes/spore-a/gtk-3.0/gtk.css`, а также компилирует X11-курсоры через `rsvg-convert` + `xcursorgen` (с кэшем `.last_color`).
* **Пресеты (`/opt/spore/themes/`):** `void-green.json`, `spore-lime.json`, `blue.json`, `orange.json`, `purple.json`.

## 2. Иконки и фирменные эмблемы (`/opt/spore/icons/`)
* **Категории исходников:** `templates/` (шаблоны папок), `mimetypes/`, `disks/`, `computer/`, `desktop/`, `home/`, `network/`, `recent/`, `trash/`, `start/`.
* **Фирменные эмблемы (`icons/emblems/`):** 17 SVG-бейджей `64×64` с алюминиевой окантовкой (`#eef2f8 -> #8c96a6`) и тёмным корпусом (`#282d38 -> #161920`), смещённых на `x="2" y="5" width="44" height="44"` для посадки на правый нижний угол папки.
* **Скрипты обслуживания:** `sync_icons.py` (развёртывание иконок и эмблем `Context=Emblems`, включая алиас `emblem-noread`), `ensure_icons.py`, `spore_self_heal.py`.

## 3. Кастомные X11-курсоры (`/opt/spore/full cursor/`)
* Набор из 24 курсоров (`cursor`, `pointer`, `text`, `grab`, `grabbing`, `move`, `crosshair`, `wait`, `progress`, ресайзы и др.) с SVG-исходниками и `.cursor`-конфигами (размеры `24 / 32 / 48 / 64 px`).
