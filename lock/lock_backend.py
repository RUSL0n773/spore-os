import os
import sys
import json
import subprocess
import ctypes
import ctypes.util
from gi.repository import GdkPixbuf

sys.path.insert(0, "/opt/spore/viget")
try:
    from bar_core import get_theme as bar_get_theme
except Exception:
    bar_get_theme = None

LIBPAM = ctypes.CDLL(ctypes.util.find_library("pam") or "libpam.so.0")
LIBC = ctypes.CDLL(ctypes.util.find_library("c") or "libc.so.6")
PAM_PROMPT_ECHO_OFF, PAM_SUCCESS = 1, 0

class PamMessage(ctypes.Structure):
    _fields_ = [("msg_style", ctypes.c_int), ("msg", ctypes.c_char_p)]

class PamResponse(ctypes.Structure):
    _fields_ = [("resp", ctypes.c_char_p), ("resp_retcode", ctypes.c_int)]

CONV_FUNC = ctypes.CFUNCTYPE(
    ctypes.c_int, ctypes.c_int,
    ctypes.POINTER(ctypes.POINTER(PamMessage)),
    ctypes.POINTER(ctypes.POINTER(PamResponse)), ctypes.c_void_p,
)

class PamConv(ctypes.Structure):
    _fields_ = [("conv", CONV_FUNC), ("appdata_ptr", ctypes.c_void_p)]

class PamHandle(ctypes.Structure):
    _fields_ = [("handle", ctypes.c_void_p)]

LIBPAM.pam_start.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(PamConv), ctypes.POINTER(PamHandle)]
LIBPAM.pam_start.restype = ctypes.c_int
LIBPAM.pam_authenticate.argtypes = [PamHandle, ctypes.c_int]
LIBPAM.pam_authenticate.restype = ctypes.c_int
LIBPAM.pam_end.argtypes = [PamHandle, ctypes.c_int]
LIBPAM.pam_end.restype = ctypes.c_int
LIBC.calloc.argtypes = [ctypes.c_size_t, ctypes.c_size_t]
LIBC.calloc.restype = ctypes.c_void_p
LIBC.strdup.argtypes = [ctypes.c_char_p]
LIBC.strdup.restype = ctypes.c_void_p

def check_password_pam(username: str, password: str) -> bool:
    try:
        p = subprocess.run(
            ["su", "-c", "true", username],
            input=password + "\n",
            text=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=4,
        )
        return p.returncode == 0
    except Exception:
        return False

HOME = os.path.expanduser("~")
THEME_JSON = os.path.join(HOME, ".config", "spore", "theme.json")
LOCK_CFG_JSON = os.path.join(HOME, ".config", "spore", "lock.json")

def get_lock_cfg() -> dict:
    try:
        with open(LOCK_CFG_JSON, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return {}
AVATAR_PATHS = [os.path.join(HOME, ".face"), os.path.join(HOME, ".config", "spore", "avatar.png")]

def hex_to_rgba(hex_str: str, alpha: float = 1.0):
    h = hex_str.lstrip("#")
    if len(h) != 6:
        return (0.48, 0.78, 0.55, alpha)
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, alpha)

def get_current_wallpaper() -> str:
    lcfg = get_lock_cfg()
    if lcfg.get("wallpaper_mode") == "custom" and os.path.isfile(lcfg.get("custom_wallpaper", "")):
        return lcfg["custom_wallpaper"]
    try:
        out = subprocess.check_output(["xfconf-query", "-c", "xfce4-desktop", "-l"], stderr=subprocess.DEVNULL, text=True)
        for line in out.splitlines():
            if "last-image" in line:
                val = subprocess.check_output(["xfconf-query", "-c", "xfce4-desktop", "-p", line.strip()], stderr=subprocess.DEVNULL, text=True).strip()
                if val and os.path.isfile(val):
                    return val
    except Exception:
        pass
    try:
        with open(THEME_JSON, "r", encoding="utf-8") as f:
            wp = json.load(f).get("wallpaper", "")
            if wp and os.path.isfile(wp):
                return wp
    except Exception:
        pass
    return ""

def get_spore_bar_theme(wp_path: str = ""):
    th = {"accent": "#7cc88c", "accent_f": (0.48, 0.78, 0.55), "bg_rgb": (10, 12, 16), "opacity": 0.85, "mode": "dark"}
    if bar_get_theme:
        try:
            lcfg = get_lock_cfg()
            use_custom = (lcfg.get("wallpaper_mode") == "custom" and os.path.isfile(lcfg.get("custom_wallpaper", "")))
            res = bar_get_theme(wp_path) if (use_custom and wp_path) else bar_get_theme()
            if isinstance(res, dict) and "accent_f" in res:
                th.update(res)
        except Exception:
            pass
    try:
        sys.path.insert(0, "/opt/spore/settings")
        from settings_core import resolve_effective_ui_theme
        eff_mode = resolve_effective_ui_theme()
        th["mode"] = eff_mode
        if eff_mode == "light":
            th["bg_rgb"] = (242, 244, 248)
    except Exception:
        pass
    return th

def load_cover_pixbuf(path: str, target_w: int, target_h: int):
    if not path or not os.path.isfile(path):
        return None
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
        src_w, src_h = pb.get_width(), pb.get_height()
        scale = max(target_w / src_w, target_h / src_h)
        new_w, new_h = max(1, int(src_w * scale)), max(1, int(src_h * scale))
        scaled = pb.scale_simple(new_w, new_h, GdkPixbuf.InterpType.BILINEAR)
        return scaled.new_subpixbuf(max(0, (new_w - target_w) // 2), max(0, (new_h - target_h) // 2), min(target_w, new_w), min(target_h, new_h))
    except Exception:
        return None

def make_blurred_pixbuf(pb, target_w: int, target_h: int):
    if pb is None:
        return None
    try:
        from PIL import Image, ImageFilter
        from gi.repository import GLib
        w, h = pb.get_width(), pb.get_height()
        rowstride = pb.get_rowstride()
        has_alpha = pb.get_has_alpha()
        mode = "RGBA" if has_alpha else "RGB"
        img = Image.frombytes(mode, (w, h), pb.get_pixels(), "raw", mode, rowstride)
        small = img.resize((max(64, w // 2), max(64, h // 2)), Image.Resampling.BILINEAR)
        blurred = small.filter(ImageFilter.GaussianBlur(radius=22)).resize((target_w, target_h), Image.Resampling.BILINEAR)
        data = GLib.Bytes.new(blurred.tobytes())
        return GdkPixbuf.Pixbuf.new_from_bytes(data, GdkPixbuf.Colorspace.RGB, has_alpha, 8, target_w, target_h, target_w * (4 if has_alpha else 3))
    except Exception:
        p1 = pb.scale_simple(max(64, target_w // 4), max(64, target_h // 4), GdkPixbuf.InterpType.BILINEAR)
        return p1.scale_simple(target_w, target_h, GdkPixbuf.InterpType.BILINEAR)

def get_battery_status():
    bat_dir = None
    ps_dir = "/sys/class/power_supply"
    if os.path.isdir(ps_dir):
        for name in sorted(os.listdir(ps_dir)):
            if name.startswith("BAT"):
                bat_dir = os.path.join(ps_dir, name)
                break
    if not bat_dir:
        return None, None
    try:
        with open(os.path.join(bat_dir, "capacity"), "r") as f:
            pct = int(f.read().strip())
        bat_sh = "/opt/spore/viget/scripts/bat-svg.sh"
        if os.path.isfile(bat_sh):
            subprocess.run([bat_sh], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
        svg_path = "/tmp/spore-bat.svg"
        pb = None
        if os.path.isfile(svg_path):
            try:
                from bar_core import load_pixbuf
                pb = load_pixbuf(svg_path, 16)
            except Exception:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(svg_path, 16, 16, True)
        return pct, pb
    except Exception:
        return None, None
