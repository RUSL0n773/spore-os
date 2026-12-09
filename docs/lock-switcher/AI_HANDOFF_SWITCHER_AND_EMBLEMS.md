# SPORE OS — Кастомный Alt+Tab, Эмблемы и Адаптивность (Handoff)

## 1. Кастомный переключатель окон (`spore-alttab.py`)
* **Путь:** `/opt/spore/switcher/spore-alttab.py`
* **Автозапуск:** `~/.config/autostart/spore-alttab.desktop`
* **Механизм работы:**
  * Прямой перехват `Alt + Tab` / `Alt + Shift + Tab` через `python-xlib` (`XGrabKey` + `grab_keyboard`) без задержек `xfsettingsd`.
  * Отслеживание истории фокуса **MRU** (`active-window-changed` у `Wnck.Screen`): текущее окно всегда №1, предыдущее — №2, повторное нажатие `Alt+Tab` мгновенно переключает между ними.
  * Фоновый кэш живых превью окон через `XComposite` (`_bg_refresh_thumbs` каждые `1.5 с`) и автоматическое переподключение редиректа при получении `SIGUSR1` (при смене обоев/темы из `settings_core.py`).
  * Активация окон двойным вызовом: `Wnck` (`unminimize` + `activate`) и X11 `ClientMessage` `_NET_ACTIVE_WINDOW` (`source_indication = 2`).
  * **Важно:** Старый системный демон `alttab` отключён (`Hidden=true` в `~/.config/autostart/alttab.desktop`).

## 2. Фирменные эмблемы SPORE OS (`icons/emblems/`)
* **Директория исходников:** `/opt/spore/icons/emblems/` (17 SVG-бейджей `64×64` с алюминиевой окантовкой `#eef2f8 -> #8c96a6` и тёмным корпусом `#282d38 -> #161920`, смещённые на `x="2" y="5" width="44" height="44"` для точной посадки на правый нижний угол папки без обрезки).
* **Синхронизация:** Интегрированы в `/opt/spore/icons/sync_icons.py` (`Context=Emblems`, включая алиас `emblem-noread` для `/root`).
* **Витрина (Showcase):** `/opt/spore/icons/emblems-showcase.html` (сетка `8×2` на фоне сине-голубых папок `preview-folder-blue.svg`).

## 3. Адаптивность и стабильность DE
* **Разрешение экрана (`xrandr`):** `spore-bar.py`, `spore-widgets.py` и `spore-settings.py` подписаны на сигналы `size-changed` и `monitors-changed` у `Gdk.Screen` — панель пересчитывает ширину и `_NET_WM_STRUT_PARTIAL`, а виджеты и окно настроек автоматически вписываются в рабочую область.
* **Тёмная верхняя панель:** Из `spore-bar.py` удалена светлая тема — верхняя панель и её попапы всегда остаются тёмными, даже при выборе светлой темы окон.
* **Демон XSettings:** Добавлена страховка автозапуска `~/.config/autostart/spore-xfsettingsd.desktop`, чтобы тема иконок `spore` и глобальные клавиши (`Print`, `F1–F12`) никогда не отваливались при загрузке.
