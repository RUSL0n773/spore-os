# SPORE OS — Система тем, динамических иконок, обоев и курсоров

Единый механизм оформления для **SPORE OS** (Void Linux / X11 / XFCE & Awesome WM). Главным источником правды для всех приложений выступает файл `~/.config/spore/theme.json`.

## Зависимости (Void Linux)
Для рендера SVG-обоев в PNG, сборки X11-курсоров и применения оформления на рабочий стол:
```bash
sudo xbps-install -S librsvg-utils xcursorgen feh
```

## Структура проекта
- `spore-theme/spore-theme` — CLI-утилита управления темами, перекраски папок, генерации обоев и сборки курсоров.
- `spore-theme/derive.py` — математика расчёта палитры в HSL, проверка контраста (WCAG) и 3 режима окраски папок.
- `spore-theme/tests/` — юнит-тесты расчёта цветов, контраста, обоев и курсоров.
- `themes/` — готовые пресеты тем (`void-green`, `blue`, `purple`, `orange`).
- `icons/templates/` — эталонные SVG-шаблоны папок (по 1 шаблону на тип папки, с метками `id="folder-back"` и `id="folder-front"`).
- `wallpapers/wallpaper.svg` — векторный шаблон обоев с логотипом SPORE (градиент с точками `id="logo-mid"` и `id="logo-highlight"`).
- `full cursor/` — исходные SVG-шаблоны и `.cursor`-конфиги для всех системных указателей (включая анимированные `wait` и `progress`).
- `spor-terminal/` — терминал на Qt/C++, отслеживающий изменения `theme.json` на лету.

## Основные команды `spore-theme`

### 1. Управление общей темой системы
При смене темы автоматически перекрашиваются системные папки, генерируются обои в `~/.cache/spore/wallpaper.png`, пересобираются X11-курсоры в `~/.local/share/icons/spore/cursors/` и обновляется рабочий стол:
- Показать доступные пресеты:
  ```bash
  spore-theme list
  ```
- Применить пресет (например, `void-green`, `blue`, `purple`, `orange`):
  ```bash
  spore-theme set void-green
  ```
- Применить пресет со своим акцентом:
  ```bash
  spore-theme set void-green --accent "#3b82f6"
  ```
- Посмотреть текущую активную тему и ревизию:
  ```bash
  spore-theme get
  ```
- Проверить валидность `theme.json`:
  ```bash
  spore-theme validate
  ```

### 2. Управление цветом папок (3 режима)
Цвет применяется ко всем системным папкам сразу в `~/.local/share/icons/spore/`:
- **Стандарт (автоматически под цвет текущей темы):**
  ```bash
  spore-theme folders standard
  ```
- **Базовые 16 цветов** (`red`, `coral`, `orange`, `amber`, `yellow`, `lime`, `green`, `emerald`, `teal`, `cyan`, `blue`, `indigo`, `purple`, `magenta`, `pink`, `slate`):
  ```bash
  spore-theme folders base16 coral
  ```
- **Личная палитра (любой свой HEX-цвет):**
  ```bash
  spore-theme folders custom "#e07a5f"
  ```

## Как добавить новый курсор или иконку папки
- **Новая папка:** скопируйте `/opt/spore/icons/templates/folder.svg` под нужным именем XDG (с метками `id="folder-back"` и `id="folder-front"`).
- **Новый курсор:** добавьте папку с `.svg` (белая обводка `#ffffff` автоматически красится в `accent`) и `.cursor`-конфигом в `/opt/spore/full cursor/`.
- Выполните `spore-theme set ...` — новые элементы автоматически соберутся и попадут в тему.

## Запуск тестов
```bash
python3 -m unittest discover -s /opt/spore/spore-theme/tests -v
```
