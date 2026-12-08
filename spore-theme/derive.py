import colorsys
import re

# --- КОНСТАНТЫ ПАЛИТРЫ СИСТЕМЫ (HSL) ---
BG_S = 0.18
BG_L = 0.07

SURFACE_L = 0.10
PANEL_L = 0.13
BORDER_L = 0.19

TEXT_S = 0.10
TEXT_L = 0.86

TEXT_DIM_S = 0.08
TEXT_DIM_L = 0.55

ACCENT_HOVER_L_OFFSET = 0.08
ICON_LAYER2_L_OFFSET = -0.15

# --- КОНСТАНТЫ ПАПОК (HSL) ---
FOLDER_FRONT_S = 0.30
FOLDER_FRONT_L = 0.58
FOLDER_BACK_L_OFFSET = -0.18

# --- ПОРОГИ КОНТРАСТА (WCAG) ---
MIN_CONTRAST_TEXT = 7.0
MIN_CONTRAST_TEXT_DIM = 4.5
MIN_CONTRAST_ACCENT = 3.0

# --- 16 БАЗОВЫХ ЦВЕТОВ ПАПОК ---
BASE_16_COLORS: dict[str, str] = {
    "red":     "#e06c75",
    "coral":   "#e8836b",
    "orange":  "#d19a66",
    "amber":   "#e5c07b",
    "yellow":  "#d9c86c",
    "lime":    "#a3be6c",
    "green":   "#7ea876",
    "emerald": "#569c7d",
    "teal":    "#56b6c2",
    "cyan":    "#61afef",
    "blue":    "#5c8ae6",
    "indigo":  "#7c7ae6",
    "purple":  "#a87ae6",
    "magenta": "#c678dd",
    "pink":    "#d975a8",
    "slate":   "#7f8c98",
}


def is_valid_hex(color: str) -> bool:
    return bool(isinstance(color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", color))


def hex_to_rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore


def hex_to_hsl(hex_color: str) -> tuple[float, float, float]:
    r, g, b = hex_to_rgb(hex_color)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return h, s, l


def hsl_to_hex(h: float, s: float, l: float) -> str:
    s = max(0.0, min(1.0, s))
    l = max(0.0, min(1.0, l))
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def relative_luminance(hex_color: str) -> float:
    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(hex_color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def ensure_min_contrast(fg_hex: str, bg_hex: str, min_ratio: float) -> tuple[str, bool]:
    if contrast_ratio(fg_hex, bg_hex) >= min_ratio:
        return fg_hex.lower(), False

    h, s, l = hex_to_hsl(fg_hex)
    while l < 0.98 and contrast_ratio(hsl_to_hex(h, s, l), bg_hex) < min_ratio:
        l += 0.01
    return hsl_to_hex(h, s, l), True


def compute_folder_pair(
    folder_mode: str,
    folder_value: str | None,
    theme_accent: str
) -> tuple[str, str]:
    mode = folder_mode.lower().strip()

    if mode == "standard":
        h, _, _ = hex_to_hsl(theme_accent)
        front = hsl_to_hex(h, FOLDER_FRONT_S, FOLDER_FRONT_L)
        back = hsl_to_hex(h, FOLDER_FRONT_S, FOLDER_FRONT_L + FOLDER_BACK_L_OFFSET)
        return front, back

    if mode == "base16":
        if not folder_value or folder_value.lower() not in BASE_16_COLORS:
            raise ValueError(f"Неизвестный базовый цвет: {folder_value}")
        base_hex = BASE_16_COLORS[folder_value.lower()]
        h, _, _ = hex_to_hsl(base_hex)
        sat = 0.12 if folder_value.lower() == "slate" else FOLDER_FRONT_S
        front = hsl_to_hex(h, sat, FOLDER_FRONT_L)
        back = hsl_to_hex(h, sat, FOLDER_FRONT_L + FOLDER_BACK_L_OFFSET)
        return front, back

    if mode == "custom":
        if not folder_value or not is_valid_hex(folder_value):
            raise ValueError(f"Некорректный HEX-цвет для custom: {folder_value}")
        h, s, l = hex_to_hsl(folder_value)
        front = folder_value.lower()
        back = hsl_to_hex(h, s, max(0.08, l + FOLDER_BACK_L_OFFSET))
        return front, back

    raise ValueError(f"Неизвестный режим папок: {folder_mode}")


def derive_theme(
    accent_hex: str,
    folder_mode: str = "standard",
    folder_value: str | None = None
) -> tuple[dict, list[str]]:
    if not is_valid_hex(accent_hex):
        raise ValueError(f"Некорректный HEX акцента: {accent_hex}")

    warnings: list[str] = []
    h, acc_s, acc_l = hex_to_hsl(accent_hex)

    bg = hsl_to_hex(h, BG_S, BG_L)
    surface = hsl_to_hex(h, BG_S, SURFACE_L)
    panel = hsl_to_hex(h, BG_S, PANEL_L)
    border = hsl_to_hex(h, BG_S, BORDER_L)

    raw_text = hsl_to_hex(h, TEXT_S, TEXT_L)
    text, adj_t = ensure_min_contrast(raw_text, bg, MIN_CONTRAST_TEXT)
    if adj_t:
        warnings.append(f"text скорректирован ({raw_text} -> {text}) для контраста >= {MIN_CONTRAST_TEXT}:1")

    raw_dim = hsl_to_hex(h, TEXT_DIM_S, TEXT_DIM_L)
    text_dim, adj_d = ensure_min_contrast(raw_dim, bg, MIN_CONTRAST_TEXT_DIM)
    if adj_d:
        warnings.append(f"text_dim скорректирован ({raw_dim} -> {text_dim}) для контраста >= {MIN_CONTRAST_TEXT_DIM}:1")

    accent, adj_a = ensure_min_contrast(accent_hex.lower(), bg, MIN_CONTRAST_ACCENT)
    if adj_a:
        warnings.append(f"accent скорректирован ({accent_hex} -> {accent}) для контраста >= {MIN_CONTRAST_ACCENT}:1")
        _, acc_s, acc_l = hex_to_hsl(accent)

    accent_hover = hsl_to_hex(h, acc_s, acc_l + ACCENT_HOVER_L_OFFSET)
    icon_layer2 = hsl_to_hex(h, acc_s, acc_l + ICON_LAYER2_L_OFFSET)

    folder_front, folder_back = compute_folder_pair(folder_mode, folder_value, accent)

    result = {
        "accent": accent,
        "colors": {
            "bg": bg,
            "surface": surface,
            "panel": panel,
            "border": border,
            "text": text,
            "text_dim": text_dim,
        },
        "derived": {
            "accent_hover": accent_hover,
            "icon_layer2": icon_layer2,
            "folder_front": folder_front,
            "folder_back": folder_back,
            "folder_strip": accent,
        },
        "folders": {
            "mode": folder_mode.lower(),
            "value": folder_value.lower() if isinstance(folder_value, str) else None,
        },
    }
    return result, warnings
