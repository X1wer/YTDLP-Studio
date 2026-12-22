"""Az Eszközök és frissítés ablak és a heti frissítésjelzés (hálózat nélkül, helyettesített frissítővel)."""
import time
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import _support  # noqa: F401

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from ytstudio import updater
from ytstudio.settings import Settings
from ytstudio.ui import theme
from ytstudio.ui.app import create_app
from ytstudio.ui.dialogs import ToolsDialog
from ytstudio.ui.main_window import MainWindow

app = create_app([])
theme.manager.apply("light")

INSTALLED = {"yt-dlp": "2026.12.12", "deno": "2.9.8", "ffmpeg": "N-128691-gcc583787bb-20261108"}


def releases() -> dict:
    return {
        "yt-dlp": updater.Release("stable", "2026.12.12", "2026-12-12", "u", "yt-dlp.exe", None, None, 23_000_000,
                                  component="yt-dlp", version="2026.12.12"),
        "deno": updater.Release("stable", "v2.9.9", "2026-12-09", "u", "deno.zip", None, None, 44_000_000,
                                component="deno", version="2.9.9"),
        "ffmpeg": updater.Release("master", "autobuild-1", "2026-12-21", "u", "ff.zip", None, None, 206_000_000,
                                  component="ffmpeg", version="N-130505-g065ec55e1d"),
    }


def wait_until(condition, timeout: float = 10.0) -> None:
    end = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > end:
            raise AssertionError("időtúllépés")
        app.processEvents()
        time.sleep(0.01)


class ToolsDialogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.bin = Path(self.tmp.name)
        self.settings = Settings(destination=self.tmp.name)
        self.settings.save = lambda: True
        patches = [patch("ytstudio.ui.dialogs.bin_dir", return_value=self.bin),
                   patch("ytstudio.ui.dialogs.tool_version", side_effect=lambda key: INSTALLED[key]),
                   patch("ytstudio.ui.dialogs.QMessageBox.warning"),
                   patch("ytstudio.ui.dialogs.QMessageBox.information")]
        self.mocks = [p.start() for p in patches]
        for p in patches:
            self.addCleanup(p.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def open(self, **kwargs) -> ToolsDialog:
        dialog = ToolsDialog(self.settings, lambda: True, **kwargs)
        self.addCleanup(self.dispose, dialog)
        dialog.show()
        wait_until(lambda: not dialog._busy)
        return dialog

    def dispose(self, dialog: ToolsDialog) -> None:
        """Az ablak a Qt-alkalmazás életében szűnjön meg. (A mockok hivatkozást tartanak rá; ha a program végéig
        élne, a Python a Qt leállása után bontaná le, és a folyamat véletlenszerűen összeomlana kilépéskor.)"""
        wait_until(lambda: not dialog._busy)
        for mock in self.mocks:
            mock.reset_mock()
        dialog._busy = ""
        dialog.close()
        dialog.deleteLater()
        app.processEvents()

    def test_one_button_checks_and_updates_all(self):
        installed = []

        def install(release, directory, current, notify):
            notify("Letöltés: 50%")
            installed.append((release.component, current, directory))
            return {"deno": "2.9.9", "ffmpeg": "N-130505-g065ec55e1d-20261221"}[release.component]

        with patch("ytstudio.updater.fetch_all", return_value=releases()), \
                patch("ytstudio.updater.install_component", side_effect=install):
            dialog = self.open()
            self.assertEqual(dialog.version_labels["deno"].text(), "2.9.8")
            self.assertFalse(dialog.install_button.isEnabled())
            QTest.mouseClick(dialog.check_button, Qt.MouseButton.LeftButton)
            wait_until(lambda: not dialog._busy)
            self.assertEqual(dialog.pending, ["deno", "ffmpeg"])
            self.assertTrue(dialog.install_button.isEnabled())
            self.assertEqual(dialog.state_labels["yt-dlp"].text(), "naprakész")
            self.assertIn("N-130505", dialog.state_labels["ffmpeg"].text())
            self.assertIn("Deno, FFmpeg", dialog.status.text())
            self.assertEqual(self.settings.last_update_check, date.today().isoformat())
            # Regresszió: a keresés után a sorok nem nyomódhatnak össze (a verziószám alja levágódott).
            for _ in range(3):
                app.processEvents()
            for key, version in dialog.version_labels.items():
                self.assertGreaterEqual(version.height(), version.minimumSizeHint().height(), key)
            QTest.mouseClick(dialog.install_button, Qt.MouseButton.LeftButton)
            wait_until(lambda: not dialog._busy)
        # Sorrend: előbb a kisebb Deno, aztán az FFmpeg; a telepített verzió a mentéshez megy.
        self.assertEqual([(c, cur) for c, cur, _d in installed], [("deno", "2.9.8"), ("ffmpeg", INSTALLED["ffmpeg"])])
        self.assertEqual(installed[0][2], self.bin)
        self.assertEqual(dialog.version_labels["ffmpeg"].text(), "N-130505-g065ec55e1d-20261221")
        self.assertEqual(dialog.state_labels["deno"].text(), "frissítve")
        self.assertEqual(dialog.pending, [])
        self.assertFalse(dialog.install_button.isEnabled())
        self.assertIn("Kész", dialog.status.text())
        dialog.close()

    def test_failed_component_is_reported_and_others_still_update(self):
        def install(release, directory, current, notify):
            if release.component == "ffmpeg":
                raise RuntimeError("Az új FFmpeg próbája nem sikerült; a régi verzió marad.")
            return "2.9.9"

        with patch("ytstudio.updater.fetch_all", return_value=releases()), \
                patch("ytstudio.updater.install_component", side_effect=install):
            dialog = self.open(check_now=True)        # a hibasáv „Összetevők frissítése” gombja így nyitja
            wait_until(lambda: not dialog._busy and dialog.pending)
            dialog._install()
            wait_until(lambda: not dialog._busy)
        self.assertEqual(dialog.state_labels["deno"].text(), "frissítve")
        self.assertIn("a régi maradt", dialog.state_labels["ffmpeg"].text())
        self.assertEqual(dialog.pending, ["ffmpeg"])
        self.assertTrue(dialog.install_button.isEnabled())
        self.mocks[2].assert_called_once()           # QMessageBox.warning a hiba szövegével
        self.assertIn("FFmpeg", self.mocks[2].call_args.args[2])
        dialog.close()

    def test_offline_check_is_explained_and_not_recorded(self):
        result = releases()
        result["deno"] = OSError("<urlopen error [Errno 11001] getaddrinfo failed>")
        with patch("ytstudio.updater.fetch_all", return_value=result):
            dialog = self.open(check_now=True)
            wait_until(lambda: not dialog._busy and dialog.status.text().strip() != "")
        self.assertEqual(dialog.state_labels["deno"].text(), "nem sikerült lekérdezni")
        self.assertIn("internetkapcsolat", dialog.status.text())
        self.assertEqual(dialog.pending, ["ffmpeg"])
        self.assertEqual(self.settings.last_update_check, "")
        dialog.close()

    def test_restore_button_only_with_backup_and_closing_blocked_while_installing(self):
        for name in ("ffmpeg.exe.bak", "ffprobe.exe.bak"):
            (self.bin / name).write_bytes(b"x")
        (self.bin / "ffmpeg.exe.bak.version").write_text("N-120000", encoding="utf-8")
        dialog = self.open()
        self.assertTrue(dialog.restore_buttons["ffmpeg"].isVisibleTo(dialog))
        self.assertFalse(dialog.restore_buttons["deno"].isVisibleTo(dialog))
        self.assertIn("N-120000", dialog.restore_buttons["ffmpeg"].toolTip())
        dialog._busy = "install"
        dialog.reject()
        self.assertTrue(dialog.isVisible())
        self.mocks[3].assert_called_once()
        dialog._busy = ""
        dialog.reject()
        self.assertFalse(dialog.isVisible())
        dialog.close()

    def test_auto_check_checkbox_saves_setting(self):
        dialog = self.open()
        self.assertTrue(dialog.auto_check.isChecked())
        dialog.auto_check.setChecked(False)
        self.assertFalse(self.settings.auto_update_check)
        dialog.close()


class WeeklyCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.settings = Settings(destination=self.tmp.name)
        self.settings.save = lambda: True
        self.window = MainWindow(self.settings)
        self.window.show()

    def tearDown(self):
        self.window.manager.jobs.clear()
        self.window.close()
        self.window.deleteLater()
        app.processEvents()
        self.tmp.cleanup()

    def test_schedule_only_when_due_and_enabled(self):
        w = self.window
        with patch("ytstudio.ui.main_window.QTimer.singleShot") as timer:
            self.assertTrue(w.schedule_update_check())
            self.settings.last_update_check = date.today().isoformat()
            self.assertFalse(w.schedule_update_check())
            self.settings.last_update_check = ""
            self.settings.auto_update_check = False
            self.assertFalse(w.schedule_update_check())
        self.assertEqual(timer.call_count, 1)

    def test_background_check_shows_notice_and_records_date(self):
        w = self.window
        with patch("ytstudio.updater.fetch_all", return_value=releases()), \
                patch("ytstudio.ui.main_window.engine.tool_version", side_effect=lambda key: INSTALLED[key]):
            w._start_update_check()
            wait_until(lambda: w.update_banner.isVisible())
        self.assertEqual(self.settings.last_update_check, date.today().isoformat())
        self.assertIn("Deno, FFmpeg", w.update_banner.message.text())
        self.assertFalse(w.banner.isVisible())
        # „Később”: a sáv eltűnik, semmi nem települ.
        later = [b for b in w.update_banner.findChildren(type(w.analyze_button)) if b.text() == "Később"][0]
        QTest.mouseClick(later, Qt.MouseButton.LeftButton)
        self.assertFalse(w.update_banner.isVisible())

    def test_nothing_shown_when_up_to_date_or_offline(self):
        w = self.window
        current = dict(INSTALLED, deno="2.9.9", ffmpeg="N-130505-g065ec55e1d-20261221")
        w._updates_checked(releases(), current)
        self.assertFalse(w.update_banner.isVisible())
        self.assertEqual(self.settings.last_update_check, date.today().isoformat())
        self.settings.last_update_check = ""
        offline = {key: OSError("getaddrinfo failed") for key in updater.ORDER}
        w._updates_checked(offline, current)
        self.assertFalse(w.update_banner.isVisible())
        self.assertEqual(self.settings.last_update_check, "")   # a következő indításkor újra próbálja


if __name__ == "__main__":
    unittest.main()
