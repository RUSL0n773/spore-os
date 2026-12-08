# SPORE OS — Руководство по отладке и ремонту `xfdesktop`, `Thunar` и `spore-bar`

Этот документ описывает реальные баги, с которыми мы столкнулись при настройке динамической перекраски выделения (`GTK3 CSS`) в **SPORE OS (Void Linux + XFCE4 + X11)**, и точные инженерные решения, которые их закрыли.

---

## 1. `xfdesktop` не меняет цвет выделения при смене обоев
### Симптомы
* При смене обоев `Thunar` начинает красить выделение в новый акцентный цвет, а рабочий стол (`xfdesktop`) остаётся со старым цветом до ручного перезапуска.
* В `settings_core.py` для обновления рабочего стола использовался вызов `xfdesktop --reload`.

### Причина
1. **Поведение GTK3:** `xfdesktop --reload` перечитывает только настройки обоев и меню из `xfconf`, но **не заставляет** GTK3 перечитать `~/.config/gtk-3.0/gtk.css` (пользовательский CSS читается только один раз при старте процесса).
2. **Состояние `:backdrop` в `XfdesktopIconView`:** Когда фокус находится в любом окне или снят, иконки рабочего стола находятся в состоянии `:backdrop`. В CSS отсутствовали селекторы `XfdesktopIconView.view:selected:backdrop` и `XfdesktopIconView .label:selected:backdrop`.
3. **Гонка при перезапуске (`xfdesktop --quit`):** Команда `xfdesktop --quit` асинхронно отправляет сигнал завершения и возвращается мгновенно. Если сразу после неё запускать новый `xfdesktop`, он стартует раньше, чем старый освободит D-Bus, и молча завершается.

### Решение
1. В генераторе темы (`/opt/spore/spore-theme/spore-theme`, функция `render_gtk_css`) добавить `:selected:backdrop` для всех вариантов селекторов `XfdesktopIconView` и `.label`.
2. В `/opt/spore/settings/settings_core.py` (функция `_reload_gtk_selection`) заменить `xfdesktop --reload` на принудительное завершение + паузу + чистый запуск:
   ```python
   subprocess.run(["xfdesktop", "--quit"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
   subprocess.run(["pkill", "-x", "xfdesktop"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
   time.sleep(0.15)
   subprocess.Popen(
       ["xfdesktop"], env=env,
       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
       start_new_session=True, close_fds=True
   )
   ```

---

## 2. Тёмные прямоугольные плашки («чернота») под подписями иконок на рабочем столе
### Симптомы
* Вокруг текста ярлыков на рабочем столе рисуются тёмно-серые/чёрные непрозрачные коробки.

### Причина
* Базовая GTK3-тема задаёт фоновый цвет для `XfdesktopIconView .label`. Если в `~/.config/gtk-3.0/gtk.css` переопределены только шрифт и цвет текста без сброса фона, остаётся тёмная подложка темы.

### Решение
В `/opt/spore/spore-theme/spore-theme` в правиле для `XfdesktopIconView.view .label` и `XfdesktopIconView .label` явно обнулить фон:
```css
window.xfdesktop-window XfdesktopIconView.view,
XfdesktopIconView.view .label,
XfdesktopIconView .label {
    background-color: transparent;
    background-image: none;
    box-shadow: none;
    border: none;
    font-family: "IBM Plex Sans", sans-serif;
    /* ... */
}
```
*(Правила с `:selected` и `:selected:backdrop` ниже по файлу сохраняют приоритет и продолжают подсвечивать выделенную подпись акцентным цветом).*

---

## 3. Патч применён в коде, но ничего не работает (и дублирование `spore-bar.py`)
### Симптомы
* Файлы `settings_core.py` или `spore-theme` обновлены и прошли `py_compile`, но при смене обоев выполняется старая логика.
* В `pgrep -af spore-bar` видны 2 и более запущенных копий панели, которые конфликтуют за события `xfconf-query -m`.

### Причина
* Верхняя панель `spore-bar.py` работает как постоянный фоновый процесс и импортирует `settings_core` в оперативную память при старте. Правки на диске не применяются до перезапуска панели.

### Решение и чек-лист диагностики для будущего ИИ
1. **Проверить живые процессы перед отладкой:**
   ```bash
   pgrep -af "spore-bar|xfdesktop|thunar"
   ```
   Если висит больше одного `spore-bar.py` — убить лишние или перезапустить панель начисто:
   ```bash
   kill \$(pgrep -f "[s]pore-bar.py") 2>/dev/null; sleep 0.2
   nohup python3 /opt/spore/viget/spore-bar.py >/dev/null 2>&1 &
   ```
2. **Проверить валидность GTK3 CSS без перезапуска X11:**
   ```bash
   python3 -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk; p = Gtk.CssProvider(); p.load_from_path("/home/rusl0n/.config/gtk-3.0/gtk.css"); print("CSS OK")'
   ```
3. **Проверить синтаксис всех изменённых Python-скриптов:**
   ```bash
   python3 -m py_compile /opt/spore/spore-theme/spore-theme /opt/spore/settings/settings_core.py /opt/spore/viget/spore-bar.py
   ```
4. **Принудительно применить профиль и перерисовать CSS/иконки/рабочий стол из терминала:**
   ```bash
   python3 -c 'import sys; sys.path.insert(0, "/opt/spore/settings"); from settings_core import get_app_cfg, apply_profile; apply_profile(get_app_cfg(), notify_bar=False)'
   ```
