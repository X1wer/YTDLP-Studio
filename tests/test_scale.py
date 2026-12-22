"""Állítható felületméret: beállítás, nagyítás, képernyőhöz igazítás, Beállítások ablak."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from _support import ROOT

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QMessageBox

from ytstudio.settings import Settings
from ytstudio.ui import theme
from ytstudio.ui.app import apply_ui_scale, create_app, current_ui_scale, ui_scale_fits
from ytstudio.ui.dialogs import SettingsDialog, scale_choices
from ytstudio.ui.main_window import MainWindow

app = create_app([])
theme.manager.apply("light")


class FakeScreen:
    def __init__(self, width: int, height: int):
        self.area = QRect(0, 0, width, height)

    def availableGeometry(self):  # noqa: N802 - Qt-név
        return self.area


class ScaleSettingTest(unittest.TestCase):
    def test_value_is_validated(self):
        self.assertEqual(Settings.from_dict({"ui_scale": 150}).ui_scale, 150)
        for bad in (130, "150", True, 0, 400):
            self.assertEqual(Settings.from_dict({"ui_scale": bad}).ui_scale, 100, bad)

    def test_apply_sets_qt_scale_factor(self):
        from ytstudio.ui import app as app_module
        with patch.dict(os.environ, {}, clear=False), patch.object(app_module, "_applied_scale", None):
            self.assertEqual(apply_ui_scale(150), 1.5)
            self.assertEqual(os.environ["QT_SCALE_FACTOR"], "1.5")
            self.assertEqual(current_ui_scale(), 150)
            # 100%-nál is beállítja, hogy újraindításkor ne a régi érték öröklődjön.
            apply_ui_scale(100)
            self.assertEqual(os.environ["QT_SCALE_FACTOR"], "1")
            apply_ui_scale(130)
            self.assertEqual(os.environ["QT_SCALE_FACTOR"], "1")

    def test_only_sizes_that_fit_the_screen_are_offered(self):
        # Full HD, 100%-os Windows-nagyítás (a tálca nélkül 1920×1032 szabad).
        self.assertTrue(ui_scale_fits(200, 1920, 1032, current=100))
        # 1366×768-as laptop: 125% még elfér, 150% már nem.
        self.assertTrue(ui_scale_fits(125, 1366, 728, current=100))
        self.assertFalse(ui_scale_fits(150, 1366, 728, current=100))
        # 150%-on futva a logikai méret kisebb: 1280×688 → 200% még elfér.
        self.assertTrue(ui_scale_fits(200, 1280, 688, current=150))
        values = [value for value, _text in scale_choices(100, FakeScreen(1366, 728))]
        self.assertEqual(values, ["100", "125"])
        # A mostani méret akkor is választható marad, ha (pl. kisebb képernyőn) már nem férne el.
        values = [value for value, _text in scale_choices(175, FakeScreen(1366, 728))]
        self.assertEqual(values, ["100", "125", "175"])
        self.assertIn("normál", dict(scale_choices(100, None))["100"])


class ScaleDialogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.settings = Settings(destination=self.tmp.name, ui_scale=150)
        self.settings.save = lambda: True

    def tearDown(self):
        self.tmp.cleanup()

    def test_settings_dialog_saves_size(self):
        dialog = SettingsDialog(self.settings)
        self.assertEqual(dialog.scale_box.value(), "150")
        dialog._save()
        self.assertFalse(dialog.scale_changed)
        dialog = SettingsDialog(self.settings)
        self.assertTrue(dialog.scale_box.set_value("100"))
        dialog._save()
        self.assertTrue(dialog.scale_changed)
        self.assertEqual(self.settings.ui_scale, 100)

    def test_main_window_offers_restart_after_size_change(self):
        window = MainWindow(self.settings)
        settings = self.settings

        class FakeDialog:
            def __init__(self, *_args):
                self.language_changed = False
                self.scale_changed = True

            def exec(self):
                settings.ui_scale = 125
                return 1

        asked = []
        with patch("ytstudio.ui.main_window.SettingsDialog", FakeDialog), \
                patch.object(QMessageBox, "question",
                             side_effect=lambda _p, title, text: asked.append((title, text)) or QMessageBox.StandardButton.No):
            window._show_settings()
        self.assertEqual(len(asked), 1)
        self.assertEqual(asked[0][0], "Méret")
        self.assertIn("újraindítása után", asked[0][1])
        self.assertFalse(getattr(window, "_restart_after_close", False))
        window.deleteLater()
        app.processEvents()

    def test_window_fits_a_small_screen(self):
        with patch.object(MainWindow, "screen", lambda _self: FakeScreen(1000, 600)):
            window = MainWindow(self.settings)
        self.assertLessEqual(window.width() + 16, 1000)
        self.assertLessEqual(window.height() + 40, 600)
        self.assertLessEqual(window.minimumWidth(), window.width())
        self.assertLessEqual(window.minimumHeight(), window.height())
        self.assertGreaterEqual(window.geometry().left(), 0)
        self.assertGreaterEqual(window.geometry().top(), 0)
        self.assertLessEqual(window.geometry().right(), 1000)
        window.deleteLater()
        app.processEvents()


class ScaledStartTest(unittest.TestCase):
    def test_selftest_runs_scaled_and_fits_the_screen(self):
        """A valódi indítás (önellenőrzés) 150%-os méretben, egy Full HD képernyőn."""
        with TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            data.mkdir()
            (data / "settings.json").write_text(json.dumps({"ui_scale": 150, "language": "hu"}), encoding="utf-8")
            (Path(tmp) / "screen.json").write_text(json.dumps({"screens": [
                {"name": "s1", "x": 0, "y": 0, "width": 1920, "height": 1080, "logicalDpi": 96,
                 "logicalBaseDpi": 96, "dpr": 1}]}), encoding="utf-8")
            env = dict(os.environ, YTDLPSTUDIO_DATA_DIR=str(data),
                       QT_QPA_PLATFORM="offscreen:configfile=screen.json")
            env.pop("QT_SCALE_FACTOR", None)
            out = Path(tmp) / "selftest.json"
            subprocess.run([sys.executable, str(ROOT / "start.py"), "--selftest", str(out)], cwd=tmp, env=env,
                           timeout=120, capture_output=True)
            result = json.loads(out.read_text(encoding="utf-8"))
        self.assertNotIn("error", result)
        self.assertEqual(result["ui_scale"], 150)
        self.assertEqual(result["window"]["dpr"], 1.5)
        self.assertEqual(result["window"]["screen"], [1280, 720])
        self.assertTrue(result["window"]["fits"])
        # A nagyítás a programból indított folyamatokra (pl. lejátszó) nem öröklődik.
        self.assertTrue(result["child_env_clean"])


if __name__ == "__main__":
    unittest.main()
