import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from derive import (
    BASE_16_COLORS,
    MIN_CONTRAST_ACCENT,
    MIN_CONTRAST_TEXT,
    MIN_CONTRAST_TEXT_DIM,
    contrast_ratio,
    derive_theme,
    is_valid_hex,
)

THEMES_DIR = Path(__file__).resolve().parents[2] / "themes"


class TestDeriveTheme(unittest.TestCase):
    def test_all_presets_contrast_and_hex(self):
        preset_files = list(THEMES_DIR.glob("*.json"))
        self.assertGreaterEqual(len(preset_files), 4, "Должно быть минимум 4 пресета")

        for pf in preset_files:
            data = json.loads(pf.read_text(encoding="utf-8"))
            res, _ = derive_theme(data["accent"])
            colors = res["colors"]
            derived = res["derived"]

            for hex_val in [*colors.values(), *derived.values(), res["accent"]]:
                self.assertTrue(is_valid_hex(hex_val), f"Невалидный HEX: {hex_val}")

            bg = colors["bg"]
            self.assertGreaterEqual(contrast_ratio(colors["text"], bg), MIN_CONTRAST_TEXT)
            self.assertGreaterEqual(contrast_ratio(colors["text_dim"], bg), MIN_CONTRAST_TEXT_DIM)
            self.assertGreaterEqual(contrast_ratio(res["accent"], bg), MIN_CONTRAST_ACCENT)

    def test_low_contrast_accent_auto_adjusts(self):
        res, warnings = derive_theme("#0a0a0a")
        self.assertTrue(len(warnings) > 0)
        self.assertGreaterEqual(
            contrast_ratio(res["accent"], res["colors"]["bg"]),
            MIN_CONTRAST_ACCENT,
        )

    def test_folder_modes(self):
        # 1. Standard
        std, _ = derive_theme("#478061", "standard", None)
        self.assertEqual(std["folders"]["mode"], "standard")
        self.assertTrue(is_valid_hex(std["derived"]["folder_front"]))

        # 2. Base16
        for name in BASE_16_COLORS:
            b16, _ = derive_theme("#478061", "base16", name)
            self.assertEqual(b16["folders"]["value"], name)
            self.assertTrue(is_valid_hex(b16["derived"]["folder_front"]))
            self.assertTrue(is_valid_hex(b16["derived"]["folder_back"]))

        # 3. Custom
        cst, _ = derive_theme("#478061", "custom", "#e07a5f")
        self.assertEqual(cst["derived"]["folder_front"], "#e07a5f")
        self.assertTrue(is_valid_hex(cst["derived"]["folder_back"]))

        with self.assertRaises(ValueError):
            derive_theme("#478061", "base16", "unknown-color")

        with self.assertRaises(ValueError):
            derive_theme("#478061", "custom", "not-a-hex")


if __name__ == "__main__":
    unittest.main()
