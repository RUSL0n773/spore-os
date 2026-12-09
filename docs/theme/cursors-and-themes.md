# SPORE OS — Система курсоров, иконок и тем (`spore-theme`)

## 1. Расположение файлов и компонентов
- **CLI-движок тем:** `/opt/spore/spore-theme/spore-theme`
- **Модуль расчёта палитры:** `/opt/spore/spore-theme/derive.py`
- **Исходники векторных курсоров (SVG + `.cursor`):** `/opt/spore/full cursor/`
- **Пресеты палитр:** `/opt/spore/themes/*.json` (`void-green`, `spore-lime`, `blue`, `orange`, `purple`)
- **Собранная пользовательская тема иконок и курсоров:** `~/.local/share/icons/spore/`
- **Активный конфиг темы:** `~/.config/spore/theme.json`
- **Системный профиль курсора по умолчанию:** `~/.icons/default/index.theme`

---

## 2. Как устроен и собирается кастомный курсор (`spore`)
1. **Геометрия SVG (`/opt/spore/full cursor/cursor/cursor.svg`):**
   - Сердцевина указателя залита тёмным (`fill="#111111"`), а внешняя обводка и тень заданы белым (`stroke="#ffffff"`, `fill="#ffffff"`).
   - Функция `recolor_cursor_svg(svg_text, accent_hex)` в `spore-theme` заменяет только `#ffffff` / `white` на переданный `accent_hex`, оставляя тёмную сердцевину нетронутой.
2. **Процесс сборки (`render_cursors(accent_hex)`):**
   - Проходит по всем `*.cursor` внутри `/opt/spore/full cursor/`.
   - Перекрашивает исходный SVG, конвертирует его в PNG нужных размеров через `rsvg-convert` и собирает бинарные X11-курсоры с помощью `xcursorgen` в `~/.local/share/icons/spore/cursors/`.
   - Автоматически создаёт все X11-симлинки и хэш-алиасы (`arrow`, `default`, `hand2`, `xterm`, `watch`, `left_ptr_watch` и т.д.).
3. **Принудительное применение без перезагрузки (`apply_cursor_theme` в `settings_core.py`):**
   - Записывает `Inherits=spore` в `~/.icons/default/index.theme`.
   - Выполняет двойное переключение `xfconf-query -c xsettings -p /Gtk/CursorThemeName` (`Adwaita` -> `spore`), чтобы X11 и оконный менеджер `xfwm4` сбросили кэш старого указателя.
   - Посылает `SIGHUP` демону `xfsettingsd` и обновляет корневой указатель через `xsetroot -cursor_name left_ptr`.

---

## 3. Важные подводные камни (для разработчиков и нейросетей)
- **Не вызывать CLI `spore-theme folders` в режиме «Единый стандарт»:**
  Внутри `spore-theme` команда `cmd_folders` вызывает общую функцию `apply_and_save()`, которая перезаписывает курсор цветом из `theme.json` и заново рендерит дефолтные обои.
- **Правильный вызов из Python (`settings_core.py`):**
  Чтобы сохранить белый курсор и не затереть обои пользователя, необходимо импортировать `spore-theme` как модуль (`importlib`) и вызывать функции по отдельности:
  1. `d_blk = eng.derive_theme(auto_acc, "custom", auto_acc)` (возвращает кортеж, нужен нулевой элемент).
  2. `eng.render_icons(d_blk["derived"]["folder_front"], d_blk["derived"]["folder_back"])` — перекраска папок под обои.
  3. `eng.render_gtk_css(auto_acc)` + перезапуск `xfdesktop` — перекраска рамки и текста выделения на рабочем столе и в Thunar (`~/.config/gtk-3.0/gtk.css`).
  4. `eng.render_cursors("#ffffff")` — сборка строго белого кастомного курсора.
