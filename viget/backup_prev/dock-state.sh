#!/bin/sh
case "$1" in
  ws)
    # Текущий рабочий стол (0, 1, 2...)
    xdotool get_desktop 2>/dev/null || echo "0"
    ;;
  running)
    # Проверяем, запущен ли процесс (возвращает "dot active" или "dot")
    if pgrep -x "$2" >/dev/null 2>&1; then
      echo "dot active"
    else
      echo "dot"
    fi
    ;;
esac
