# Кастомные иконки, динамическое выделение и оформление рабочего стола SPORE OS

## 1. Архитектура авторского пакета иконок (`/opt/spore/icons/`)
Все векторные исходники (`64x64`, `SVG`) хранятся в `/opt/spore/icons/` в единой алюминиево-графитовой палитре (`#e5e9f0` / `#aeb7c4` / `#747d8c` + `#20242c`) и чистых светлых листах документов (`#f8fafc` -> `#cbd5e1`):

- `computer/computer.svg` — алюминиевый монитор с прямоугольной стойкой и двумя передними опорами (`computer`, `gnome-fs-client`, `system`).
- `home/user-home.svg` — строгий квадратный 2D-дом с трубой, тенью от крыши и арочным входом (`user-home`, `go-home`, `folder-home`, `gnome-fs-home`).
- `desktop/user-desktop.svg` — крупный план угла рабочего стола с ярлыками и нижней панелью задач (`user-desktop`, `desktop`, `gnome-fs-desktop`).
- `network/network-workgroup.svg` — алюминиево-графитовый сетевой узел/хаб (`network-workgroup`, `network-server`, `folder-remote`).
- `disks/drive-harddisk.svg` — изометрический 3D NVMe-накопитель, выровненный по нижней линии основания с домашней папкой (`drive-harddisk`, `drive-harddisk-solidstate`, `drive-removable-media`).
- `recent/document-open-recent.svg` — изометрическая 3D-шайба времени со стрелками широкой галочкой (`document-open-recent`, `folder-recent`, `appointment-soon`).
- `trash/user-trash.svg` и `trash/user-trash-full.svg` — пустая и заполненная корзина в алюминиевой палитре.
- `mimetypes/` — полный набор векторных иконок файлов с разделением пустых и заполненных файлов:
  - `application-x-zerosize.svg` (`empty`, `text-x-generic-template`) — пустой лист без строк для файлов `0 байт`.
  - `text-x-generic.svg` (`text-plain`, `application-octet-stream`, `unknown`, `text-x-log`) — лист с тремя строчками для непустых файлов.
  - `x-office-document.svg`, `x-office-spreadsheet.svg`, `application-pdf.svg`, `text-x-markdown.svg`, `text-html.svg`, `text-x-script.svg`, `application-x-executable.svg`, `application-x-archive.svg`, `application-x-cd-image.svg`, `image-x-generic.svg`, `video-x-generic.svg`, `audio-x-generic.svg`, `font-x-generic.svg`.
- `showcase.html` — презентационная светлая HTML-страница со всеми иконками и металлическим заголовком `SPORE OS icons`.

## 2. Автосинхронизация с темой `spore` (`sync_icons.py`)
- Скрипт `/opt/spore/icons/sync_icons.py` атомарно (`os.replace`) синхронизирует все SVG из `/opt/spore/icons/` в `~/.local/share/icons/spore/scalable/{places,devices,actions,mimetypes}/` и рендерит PNG-размеры `16x16`..`64x64` через `rsvg-convert`, а также регистрирует разделы `Devices`, `MimeTypes`, `Actions` в `index.theme` с наследованием `Inherits=Adwaita,hicolor`.
- Вызов `subprocess.run([sys.executable, "/opt/spore/icons/sync_icons.py"], check=False)` вшит в конец `render_icons()` внутри `/opt/spore/spore-theme/spore-theme`, поэтому при любой смене обоев или цветовой схемы папки перекрашиваются, а авторские иконки автоматически восстанавливаются.

## 3. Динамическое выделение (Thunar 4.20 + xfdesktop) и шрифт рабочего стола
- **Точные CSS-селекторы Thunar 4.20 (`~/.config/gtk-3.0/gtk.css`):** в Thunar 4.19+ / 4.20 виджет значков использует CSS-узел `widget.view` вместо устаревшего `ExoIconView`:
  - `.thunar .standard-view.frame widget.view:selected` (режим значков)
  - `.thunar .standard-view.frame treeview.view:selected` (режим списка)
  - `.thunar .sidebar .view *:selected` (боковая панель)
  - `XfdesktopIconView.view:selected` (рабочий стол)
- **Шрифт рабочего стола:** установлен пакет `font-ibm-plex-ttf` (Void Linux). Подписи иконок на рабочем столе (`XfdesktopIconView.view .label`) оформлены шрифтом **`IBM Plex Sans` (`13px`, `font-weight: 500`, `letter-spacing: 0.25px`)** с белым цветом `#ffffff` и мягкой тенью `0 1px 3px rgba(0, 0, 0, 0.9)`.
- **Важное правило GTK3 CSS:** в GTK3 CSS **не поддерживается `!important`** (вызывает ошибку `Theme parsing error: Junk at end of value` и сбрасывает весь блок правил `gtk.css`).
- **Обновление цвета при смене обоев:** GTK3 читает `~/.config/gtk-3.0/gtk.css` при запуске процесса, поэтому для применения нового цвета выделения в Thunar нужен перезапуск демона (`thunar -q` -> запуск `thunar --daemon` через `subprocess.Popen(..., start_new_session=True, close_fds=True)`).
