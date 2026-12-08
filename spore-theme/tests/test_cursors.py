import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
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


class TestCursorsRender(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="spore_cur_test_"))
        self.orig_cursors_dir = spore_theme.TARGET_CURSORS_DIR
        spore_theme.TARGET_CURSORS_DIR = self.tmp_dir / "cursors"

    def tearDown(self):
        spore_theme.TARGET_CURSORS_DIR = self.orig_cursors_dir
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    @unittest.skipUnless(
        shutil.which("rsvg-convert") and shutil.which("xcursorgen"),
        "rsvg-convert или xcursorgen не установлены",
    )
    def test_build_cursors_for_two_themes(self):
        # 1. Собираем курсоры для зелёной темы
        with mock.patch("subprocess.run", wraps=spore_theme.subprocess.run) as mock_run:
            def side_effect(cmd, *args, **kwargs):
                if cmd and next(iter(cmd), None) in ("rsvg-convert", "xcursorgen"):
                    return mock_run._mock_wraps(cmd, *args, **kwargs)
                return mock.MagicMock(stdout="")

            mock_run.side_effect = side_effect
            spore_theme.render_cursors("#478061")

        out_dir = spore_theme.TARGET_CURSORS_DIR
        for required in ("left_ptr", "pointer", "text", "wait", "progress"):
            target = out_dir / required
            self.assertTrue(target.exists(), f"Не собрался бинарник курсора: {required}")
            self.assertGreater(target.stat().st_size, 100)

        for alias in ("hand2", "xterm", "watch", "left_ptr_watch", "08e8e1c95fe2fc01f976f1e063a24ccd"):
            alias_path = out_dir / alias
            self.assertTrue(alias_path.is_symlink(), f"Не создался X11-алиас: {alias}")

        green_ptr = (out_dir / "left_ptr").read_bytes()

        # 2. Пересобираем курсоры для синей темы и проверяем, что бинарник изменился
        with mock.patch("subprocess.run", wraps=spore_theme.subprocess.run) as mock_run:
            def side_effect(cmd, *args, **kwargs):
                if cmd and next(iter(cmd), None) in ("rsvg-convert", "xcursorgen"):
                    return mock_run._mock_wraps(cmd, *args, **kwargs)
                return mock.MagicMock(stdout="")

            mock_run.side_effect = side_effect
            spore_theme.render_cursors("#3b82f6")

        blue_ptr = (out_dir / "left_ptr").read_bytes()
        self.assertNotEqual(green_ptr, blue_ptr, "Курсоры для двух разных тем не должны быть идентичны")


if __name__ == "__main__":
    unittest.main()
