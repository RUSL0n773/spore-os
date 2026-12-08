import os, sys, math
from datetime import datetime, timezone, timedelta
import cairo

sys.path.insert(0, "/opt/spore/viget")
try:
    from bar_core import get_theme as _bar_get_theme
except Exception:
    _bar_get_theme = None

def get_panel_accent():
    if _bar_get_theme:
        try:
            th = _bar_get_theme()
            if isinstance(th, dict) and "accent_f" in th:
                return tuple(th["accent_f"])
        except Exception:
            pass
    return (0.38, 0.69, 0.52)

CITIES = [
    ("Амстердам", "АМС", 1),
    ("Москва", "МСК", 3),
    ("Токио", "ТОК", 9),
    ("Нью-Йорк", "НЙК", -5),
]

def _rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()

def draw_analog_dial(cr, cx, cy, rad, dt, dark=False, show_nums=True, top_tag="", bot_tag="", accent=(1.0, 0.58, 0.0)):
    cr.save()
    # Фон циферблата
    cr.arc(cx, cy, rad, 0, 2 * math.pi)
    if dark:
        cr.set_source_rgb(0.085, 0.085, 0.09)
    else:
        cr.set_source_rgb(0.97, 0.97, 0.98)
    cr.fill()

    # Минутные и часовые метки
    for i in range(60):
        ang = (i / 60.0) * 2 * math.pi - math.pi / 2
        is_hr = (i % 5 == 0)
        r_out = rad * 0.92
        r_in = rad * (0.81 if is_hr else 0.87)
        cr.set_line_width(max(1.0, rad * (0.026 if is_hr else 0.012)))
        if dark:
            cr.set_source_rgba(1, 1, 1, 0.88 if is_hr else 0.32)
        else:
            cr.set_source_rgba(0.0, 0.0, 0.0, 0.92 if is_hr else 0.34)
        cr.move_to(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in)
        cr.line_to(cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out)
        cr.stroke()

    # Цифры 1..12 (для Часы I и Город I)
    if show_nums:
        cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(rad * 0.21)
        cr.set_source_rgb(1, 1, 1) if dark else cr.set_source_rgb(0.0, 0.0, 0.0)
        r_num = rad * 0.68
        for h_num in range(1, 13):
            ang = (h_num / 12.0) * 2 * math.pi - math.pi / 2
            s = str(h_num)
            ext = cr.text_extents(s)
            tx = cx + math.cos(ang) * r_num - (ext.width / 2 + ext.x_bearing)
            ty = cy + math.sin(ang) * r_num - (ext.height / 2 + ext.y_bearing)
            cr.move_to(tx, ty)
            cr.show_text(s)

    # Код города и сдвиг часов внутри циферблата
    if top_tag:
        cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(rad * 0.17)
        cr.set_source_rgba(1, 1, 1, 0.65) if dark else cr.set_source_rgba(0.0, 0.0, 0.0, 0.65)
        ext = cr.text_extents(top_tag)
        cr.move_to(cx - ext.width / 2, cy - rad * 0.26)
        cr.show_text(top_tag)
    if bot_tag:
        cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(rad * 0.16)
        cr.set_source_rgba(1, 1, 1, 0.55) if dark else cr.set_source_rgba(0.0, 0.0, 0.0, 0.58)
        ext = cr.text_extents(bot_tag)
        cr.move_to(cx - ext.width / 2, cy + rad * 0.40)
        cr.show_text(bot_tag)

    sec = dt.second + dt.microsecond / 1e6
    mins = dt.minute + sec / 60.0
    hrs = (dt.hour % 12) + mins / 60.0

    # Часовая и минутная стрелки
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    hand_col = (1.0, 1.0, 1.0) if dark else (0.0, 0.0, 0.0)
    cr.set_source_rgb(*hand_col)

    ang_h = (hrs / 12.0) * 2 * math.pi - math.pi / 2
    cr.set_line_width(max(2.0, rad * 0.052))
    cr.move_to(cx, cy)
    cr.line_to(cx + math.cos(ang_h) * rad * 0.50, cy + math.sin(ang_h) * rad * 0.50)
    cr.stroke()

    ang_m = (mins / 60.0) * 2 * math.pi - math.pi / 2
    cr.set_line_width(max(1.6, rad * 0.036))
    cr.move_to(cx, cy)
    cr.line_to(cx + math.cos(ang_m) * rad * 0.76, cy + math.sin(ang_m) * rad * 0.76)
    cr.stroke()

    # Секундная стрелка (оранжевая/акцентная как в Apple)
    ang_s = (sec / 60.0) * 2 * math.pi - math.pi / 2
    cr.set_source_rgb(*accent)
    cr.set_line_width(max(1.0, rad * 0.018))
    cr.move_to(cx - math.cos(ang_s) * rad * 0.16, cy - math.sin(ang_s) * rad * 0.16)
    cr.line_to(cx + math.cos(ang_s) * rad * 0.84, cy + math.sin(ang_s) * rad * 0.84)
    cr.stroke()

    cr.arc(cx, cy, max(2.2, rad * 0.042), 0, 2 * math.pi)
    cr.fill()
    cr.set_source_rgb(*hand_col)
    cr.arc(cx, cy, max(1.0, rad * 0.018), 0, 2 * math.pi)
    cr.fill()
    cr.restore()

def draw_widget_card(cr, wtype, W, H, accent=None):
    if accent is None:
        accent = get_panel_accent()
    cr.set_antialias(cairo.ANTIALIAS_BEST)
    now_local = datetime.now()
    now_utc = datetime.now(timezone.utc)

    if wtype == "clock_round":
        # 1x1: Часы I (чистый белый циферблат с цифрами без тёмной рамки)
        draw_analog_dial(cr, W / 2.0, H / 2.0, min(W, H) * 0.47, now_local, dark=False, show_nums=True, accent=accent)

    elif wtype == "clock_sq":
        # 1x1: Часы II (тёмный скруглённый квадрат + циферблат без цифр)
        _rrect(cr, 0, 0, W, H, 26)
        cr.set_source_rgba(0.045, 0.045, 0.05, 0.97)
        cr.fill()
        _rrect(cr, 0.75, 0.75, W - 1.5, H - 1.5, 26)
        cr.set_source_rgba(1, 1, 1, 0.09); cr.set_line_width(1.0); cr.stroke()
        draw_analog_dial(cr, W / 2.0, H / 2.0, min(W, H) * 0.41, now_local, dark=False, show_nums=False, accent=accent)

    elif wtype == "city_sq":
        # 1x1: Город I (квадрат с кодом города и сдвигом)
        _rrect(cr, 0, 0, W, H, 26)
        cr.set_source_rgba(0.045, 0.045, 0.05, 0.97)
        cr.fill()
        _rrect(cr, 0.75, 0.75, W - 1.5, H - 1.5, 26)
        cr.set_source_rgba(1, 1, 1, 0.09); cr.set_line_width(1.0); cr.stroke()
        draw_analog_dial(cr, W / 2.0, H / 2.0, min(W, H) * 0.41, now_local, dark=False, show_nums=True, top_tag="АМС", bot_tag="+0 Ч", accent=accent)

    elif wtype == "world_wide":
        # 2x1: Мировые часы (широкая тёмная карточка с 4 городами)
        _rrect(cr, 0, 0, W, H, 26)
        cr.set_source_rgba(0.045, 0.045, 0.05, 0.97)
        cr.fill()
        _rrect(cr, 0.75, 0.75, W - 1.5, H - 1.5, 26)
        cr.set_source_rgba(1, 1, 1, 0.09); cr.set_line_width(1.0); cr.stroke()

        pad_x = 18.0
        col_w = (W - pad_x * 2) / 4.0
        rad = min(col_w * 0.41, H * 0.24)
        cy = 18.0 + rad
        local_off = round((now_local.astimezone().utcoffset().total_seconds()) / 3600)

        for idx, (cname, _, tz_h) in enumerate(CITIES):
            cx = pad_x + col_w * (idx + 0.5)
            cdt = now_utc + timedelta(hours=tz_h)
            is_night = (cdt.hour < 6 or cdt.hour >= 18)
            draw_analog_dial(cr, cx, cy, rad, cdt, dark=is_night, show_nums=False, accent=accent)

            cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(11.5)
            cr.set_source_rgb(0.96, 0.97, 0.98)
            ext = cr.text_extents(cname)
            cr.move_to(cx - ext.width / 2, cy + rad + 20)
            cr.show_text(cname)

            day_diff = (cdt.date() - now_local.date()).days
            day_str = "Сегодня" if day_diff == 0 else ("Завтра" if day_diff > 0 else "Вчера")
            cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(10.0)
            cr.set_source_rgba(1, 1, 1, 0.52)
            ext2 = cr.text_extents(day_str)
            cr.move_to(cx - ext2.width / 2, cy + rad + 34)
            cr.show_text(day_str)

            dh = tz_h - local_off
            diff_str = f"{dh:+d} Ч" if dh != 0 else "+0 Ч"
            ext3 = cr.text_extents(diff_str)
            cr.move_to(cx - ext3.width / 2, cy + rad + 47)
            cr.show_text(diff_str)
