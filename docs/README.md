# SPORE OS — База знаний (v0.0.1.5 Alpha)

Документация организована по структуре модулей проекта (`/opt/spore`, в Live-ISO — `/opt/spore`).

## Разделы
* [AI_RULES.md](./AI_RULES.md) — **Обязательный файл для AI-моделей**: жёсткие правила, Anti-Footguns, команды проверки и перезапуска.
* [ROADMAP.md](./ROADMAP.md) — Текущий статус (`0.0.1.5 Alpha`), план к `0.0.5 Alpha` -> `0.1 Beta` и развитие экосистемы **Fern**.
* [panel/PANEL.md](./panel/PANEL.md) — Верхняя панель **SPORE Canopy** (`viget/`), центральный остров OSD, таскбар, меню «Пуск», превью окон и демон уведомлений (`spore-notifyd.py`).
* [settings/SETTINGS.md](./settings/SETTINGS.md) — Центр настроек (`settings/`), `settings_core.py`, `ThemeApplyGuard`, перекраска заголовков `xfwm4` и утилита дисплея.
* [theme/THEME_AND_ICONS.md](./theme/THEME_AND_ICONS.md) — Движок темизации (`spore-theme/`), 24-сегментный HSV-анализ обоев, авторские SVG-иконки, 17 эмблем и X11-курсоры.
* [apps/CALENDAR_AND_WIDGETS.md](./apps/CALENDAR_AND_WIDGETS.md) — Нативный **Календарь SPORE** (`calendar/`), локальный HTTP API и виджеты (`widgets/`).
* [lock-switcher/LOCK_AND_SWITCHER.md](./lock-switcher/LOCK_AND_SWITCHER.md) — Экран блокировки (`lock/`), защита VT/сна и кастомный `Alt+Tab` (`switcher/`).
* [installer-iso/INSTALLER_AND_ISO.md](./installer-iso/INSTALLER_AND_ISO.md) — Графический установщик (`installer/`), сборка Live-ISO (`void-mklive`), локализация `RU/EN` и оптимизации Void Linux.
