import importlib.machinery
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SPORE_THEME_BIN = Path(__file__).resolve().parent.parent / "spore-theme"
loader = importlib.machinery.SourceFileLoader("spore_theme_cli", str(SPORE_THEME_BIN))
spec = importlib.util.spec_from_loader(loader.name, loader)
spore_theme = importlib.util.module_from_spec(spec)
loader.exec_module(spore_theme)


class TestWallpaperRender(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="spore_wp_test_"))
        self.orig_cache_dir = spore_theme.CACHE_DIR
        self.orig_wp_out = spore_theme.WALLPAPER_OUT
        spore_theme.CACHE_DIR = self.tmp_dir
        spore_theme.WALLPAPER_OUT = self.tmp_dir / "wallpaper.png"

    def tearDown(self):
        spore_theme.CACHE_DIR = self.orig_cache_dir
        spore_theme.WALLPAPER_OUT = self.orig_wp_out
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    @unittest.skipUnless(shutil.which("rsvg-convert"), "rsvg-convert не установлен")
    def test_render_two_themes(self):
        # 1. Тестируем тему void-green
        green_derived, _ = spore_theme.derive_theme("#478061", "standard", None)
        with mock.patch("subprocess.run", wraps=spore_theme.subprocess.run) as mock_run:
            # Блокируем реальный перезапуск рабочего стола во время теста
            def side_effect(cmd, *args, **kwargs):
                if cmd[0] == "rsvg-convert":
                    return mock_run._mock_wraps(cmd, *args, **kwargs)
                return mock.MagicMock(stdout="")

            mock_run.side_effect = side_effect
            spore_theme.render_wallpaper(
                green_derived["derived"]["icon_layer2"],
                green_derived["derived"]["accent_hover"],
            )

        self.assertTrue(spore_theme.WALLPAPER_OUT.exists(), "PNG для void-green не создался")
        green_bytes = spore_theme.WALLPAPER_OUT.read_bytes()
        self.assertGreater(len(green_bytes), 1000)

        # 2. Тестируем вторую тему (синий акцент)
        blue_derived, _ = spore_theme.derive_theme("#3b82f6", "standard", None)
        with mock.patch("subprocess.run", wraps=spore_theme.subprocess.run) as mock_run:
            def side_effect(cmd, *args, **kwargs):
                if cmd[0] == "rsvg-convert":
                    return mock_run._mock_wraps(cmd, *args, **kwargs)
                return mock.MagicMock(stdout="")

            mock_run.side_effect = side_effect
            spore_theme.render_wallpaper(
                blue_derived["derived"]["icon_layer2"],
                blue_derived["derived"]["accent_hover"],
            )

        self.assertTrue(spore_theme.WALLPAPER_OUT.exists(), "PNG для blue не создался")
        blue_bytes = spore_theme.WALLPAPER_OUT.read_bytes()
        self.assertNotEqual(green_bytes, blue_bytes, "Обои для двух разных тем не должны совпадать по байтам")


if __name__ == "__main__":
    unittest.main()
