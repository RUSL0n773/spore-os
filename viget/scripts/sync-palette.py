#!/usr/bin/env python3
import os, json, subprocess

WALLPAPER = os.path.expanduser("~/.cache/spore/wallpaper.png")
THEME_JSON = os.path.expanduser("~/spore/theme.json")
OUT_SCSS = os.path.expanduser("~/spore/viget/auto-theme.scss")

accent = "#52e098"  # дефолтный био-зеленый SPORE

# 1. Пробуем достать доминирующий цвет из обоев (через ImageMagick или PIL)
if os.path.exists(WALLPAPER):
    try:
        from PIL import Image
        img = Image.open(WALLPAPER).convert("RGB").resize((50, 50))
        pixels = list(img.getdata())
        # Фильтруем слишком черные и белые пиксели, ищем насыщенный цвет
        vibrant = [
            p for p in pixels
            if 45 < max(p) < 245 and (max(p) - min(p)) > 35
        ]
        if vibrant:
            r = sum(p[0] for p in vibrant) // len(vibrant)
            g = sum(p[1] for p in vibrant) // len(vibrant)
            b = sum(p[2] for p in vibrant) // len(vibrant)
            accent = f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        # Если PIL нет, проверяем theme.json
        if os.path.exists(THEME_JSON):
            try:
                with open(THEME_JSON) as f:
                    data = json.load(f)
                    accent = data.get("accent", accent)
            except Exception:
                pass

# Переводим HEX в RGB для полупрозрачных подложек и нижней линии
h = accent.lstrip("#")
rgb = tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

scss_content = f"""// Автоматически сгенерировано из палитры обоев/темы
$accent: {accent};
$accent-border: rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, 0.45);
$accent-soft: rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, 0.16);
"""

with open(OUT_SCSS, "w") as f:
    f.write(scss_content)

subprocess.run(["eww", "reload"], stderr=subprocess.DEVNULL)
print(f"Палитра обновлена! Цвет нижней линии и акцентов: {accent}")
