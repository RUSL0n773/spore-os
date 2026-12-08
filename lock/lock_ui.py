import os
import math
import cairo
from gi.repository import Gtk, Gdk, GdkPixbuf
from lock_backend import AVATAR_PATHS, get_lock_cfg

def draw_avatar_circle(widget, cr, username: str):
    w, h = widget.get_allocated_width(), widget.get_allocated_height()
    cx, cy, radius = w / 2.0, h / 2.0, 47.0
    ava_file = next((p for p in AVATAR_PATHS if os.path.isfile(p)), None)

    cr.save()
    cr.arc(cx, cy, radius, 0, 2 * math.pi)
    cr.clip()
    if ava_file:
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(ava_file, int(radius * 2), int(radius * 2), False)
            Gdk.cairo_set_source_pixbuf(cr, pb, cx - radius, cy - radius)
            cr.paint()
        except Exception:
            ava_file = None
    if not ava_file:
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.14)
        cr.paint()
        initials = (username[:2] if len(username) >= 2 else username[:1]).upper()
        cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(28)
        ext = cr.text_extents(initials)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.90)
        cr.move_to(cx - (ext.width / 2 + ext.x_bearing), cy - (ext.height / 2 + ext.y_bearing))
        cr.show_text(initials)
    cr.restore()

    cr.set_source_rgba(1.0, 1.0, 1.0, 0.25)
    cr.set_line_width(1.5)
    cr.arc(cx, cy, radius, 0, 2 * math.pi)
    cr.stroke()
    return False

def apply_lock_css(th: dict):
    r, g, b = th.get("accent_f", (0.48, 0.78, 0.55))
    ri, gi_c, bi = int(r * 255), int(g * 255), int(b * 255)
    bg_rgb = th.get("bg_rgb", (10, 12, 16))
    is_lt = (th.get("mode") == "light")
    opacity = min(0.55, max(0.42, th.get("opacity", 0.85) * 0.72)) if is_lt else th.get("opacity", 0.85)
    acc_rgb = th.get("accent", f"rgb({ri}, {gi_c}, {bi})")
    acc_border = f"rgba({ri}, {gi_c}, {bi}, 0.55)"
    bar_bg = f"rgba({bg_rgb[0]}, {bg_rgb[1]}, {bg_rgb[2]}, {opacity})"
    bar_fg = "#1b1b1f" if is_lt else "#eef2f0"
    bar_sub = "#4e525c" if is_lt else "rgba(255,255,255,0.78)"
    bar_hov = "rgba(0,0,0,0.08)" if is_lt else "rgba(255,255,255,0.12)"
    cstyle = get_lock_cfg().get("clock_style", "bold")
    c_map = {
        "bold": ('"IBM Plex Sans", sans-serif', "800", "-2.5px"),
        "light": ('"Inter", "IBM Plex Sans", sans-serif', "200", "-1px"),
        "round": ('"Cantarell", "IBM Plex Sans", sans-serif', "700", "-1.5px"),
        "serif": ('"Liberation Serif", "DejaVu Serif", serif', "700", "-1px"),
    }
    clk_fam, clk_w, clk_ls = c_map.get(cstyle, c_map["bold"])
    css = f"""
    * {{ text-shadow: none; -gtk-icon-shadow: none; }}
    window, entry, button {{ font-family: "IBM Plex Sans", sans-serif; }}
    label.lock-amb-time {{ font-family: {clk_fam}; font-size: 112px; font-weight: {clk_w}; color: rgba(255,255,255,0.97); font-feature-settings: "tnum"; letter-spacing: {clk_ls}; margin-bottom: -12px; margin-left: -6px; }}
    label.lock-amb-date {{ font-family: {clk_fam}; font-size: 24px; font-weight: 500; color: rgba(255,255,255,0.88); }}
    .lock-minibar {{ background-image: none; background-color: {bar_bg}; border-bottom: 1.5px solid {acc_border}; }}
    .lock-lang-text {{ font-size: 12px; font-weight: 600; color: {bar_fg}; }}
    .lock-caps-text {{ font-size: 11px; font-weight: 700; color: #ffd60a; }}
    .lock-mini-time {{ font-size: 12px; font-weight: 700; color: {bar_fg}; font-feature-settings: "tnum"; }}
    .lock-mini-date {{ font-size: 12px; font-weight: 500; color: {bar_sub}; }}
    .lock-mini-sep {{ font-size: 11px; font-weight: bold; color: {acc_rgb}; }}
    .lock-pwr-btn {{ background-image: none; box-shadow: none; background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 0px 8px; min-height: 22px; color: {bar_fg}; font-size: 11px; font-weight: 500; }}
    .lock-pwr-btn:hover {{ background-color: {bar_hov}; color: {bar_fg}; }}
    .lock-pwr-danger:hover {{ background-color: rgba(255,69,58,0.16); color: #ff453a; }}
    .lock-pwr-confirm {{ background-color: rgba(255,69,58,0.26); border-color: #ff453a; color: #ff453a; font-weight: 700; }}
    .lock-username {{ font-size: 20px; font-weight: 600; color: #ffffff; letter-spacing: 0.2px; }}
    .lock-mac-box {{ background-color: rgba(255,255,255,0.15); border: 1px solid rgba(255,255,255,0.24); border-radius: 9px; }}
    .lock-mac-box-error {{ border-color: #ff453a; }}
    .lock-entry, .lock-entry:focus, .lock-entry:backdrop {{ background-image: none; background-color: transparent; border: none; box-shadow: none; outline: none; color: #ffffff; font-size: 14px; caret-color: #ffffff; }}
    .lock-arrow-btn {{ background: transparent; border: none; box-shadow: none; color: rgba(255,255,255,0.45); font-size: 20px; padding: 0px 4px; min-width: 24px; }}
    .lock-arrow-btn:hover, .lock-arrow-active {{ color: {acc_rgb}; }}
    .lock-status {{ font-size: 12px; font-weight: 500; color: #ff453a; min-height: 18px; }}
    """
    provider = Gtk.CssProvider()
    provider.load_from_data(css.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 10)


def make_lock_pwr_icon(kind: str, size: int = 14, is_light: bool = False):
    import math
    da = Gtk.DrawingArea()
    da.set_size_request(size, size)
    da.set_valign(Gtk.Align.CENTER)
    def on_draw(w, cr):
        if getattr(w, 'is_danger_hov', False):
            cr.set_source_rgba(1.0, 0.27, 0.23, 0.95)
        elif is_light:
            cr.set_source_rgba(0.11, 0.11, 0.12, 0.90)
        else:
            cr.set_source_rgba(0.93, 0.95, 0.94, 0.90)
        cr.set_line_width(1.9)
        cr.set_line_cap(1)
        cr.set_line_join(1)
        s = size / 24.0
        cr.scale(s, s)
        if kind == "sleep":
            cr.arc(12.2, 12.0, 8.0, 0.06 * math.pi, 1.46 * math.pi)
            cr.arc_negative(17.0, 7.0, 5.8, 0.96 * math.pi, 0.56 * math.pi)
            cr.close_path(); cr.stroke()
        elif kind == "reboot":
            r_arc = 7.5
            cr.arc(12.0, 12.0, r_arc, -0.82 * math.pi, -0.06 * math.pi); cr.stroke()
            ex1, ey1 = 12.0 + r_arc * math.cos(-0.06 * math.pi), 12.0 + r_arc * math.sin(-0.06 * math.pi)
            cr.move_to(ex1 - 2.7, ey1 - 2.3); cr.line_to(ex1, ey1); cr.line_to(ex1 + 2.3, ey1 - 2.7); cr.stroke()
            cr.arc(12.0, 12.0, r_arc, 0.18 * math.pi, 0.94 * math.pi); cr.stroke()
            ex2, ey2 = 12.0 + r_arc * math.cos(0.94 * math.pi), 12.0 + r_arc * math.sin(0.94 * math.pi)
            cr.move_to(ex2 + 2.7, ey2 + 2.3); cr.line_to(ex2, ey2); cr.line_to(ex2 - 2.3, ey2 + 2.7); cr.stroke()
        elif kind == "off":
            cr.move_to(12.0, 3.6); cr.line_to(12.0, 11.2); cr.stroke()
            cr.arc(12.0, 12.5, 7.3, -0.25 * math.pi, 1.25 * math.pi); cr.stroke()
        return False
    da.connect("draw", on_draw)
    return da
