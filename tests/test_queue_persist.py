"""A letöltési sor megőrzése: mentés kilépéskor, visszatöltés induláskor, elvetés, munkamappák."""
import json
import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import _support  # noqa: F401

from PySide6.QtTest import QTest

from ytstudio.core import DownloadOptions, Subtitle, options_from_dict, options_to_dict
from ytstudio.engine import TEMP_DIR_NAME, job_workdir
from ytstudio.errors import FriendlyError
from ytstudio.settings import Settings, data_dir
from ytstudio.ui import theme
from ytstudio.ui.app import create_app
from ytstudio.ui.queue import DownloadManager, QueuePanel

ZOO = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
app = create_app([])
theme.manager.apply("light")


def options(dest: str, **changes) -> DownloadOptions:
    return DownloadOptions(url=ZOO, dest=dest, **changes)


class OptionsRoundTripTest(unittest.TestCase):
    def test_round_trip_through_json(self):
        original = options("C:/Letöltések", mode="video", container="mkv", quality="720", start=5.0, end=12.5,
                           duration=19.0, subtitles=[Subtitle("hu", "translated", "Magyar", "en")],
                           audio_selectors=["ba[language=de]"], audio_languages=["de"], embed_subtitles=True,
                           title="Me at the zoo")
        restored = options_from_dict(json.loads(json.dumps(options_to_dict(original))))
        self.assertEqual(restored, original)

    def test_invalid_or_foreign_values_are_rejected(self):
        good = options_to_dict(options("C:/x"))
        for bad in ({"url": "file:///C:/Windows"}, {"mode": "shell"}, {"audio_selectors": ["ba;calc"],
                                                                         "audio_languages": ["de"]},
                    {"dest": ""}, {"quality": "999999"}):
            with self.assertRaises(ValueError, msg=bad):
                options_from_dict({**good, **bad})
        with self.assertRaises(ValueError):
            options_from_dict(["nem", "szótár"])
        # Ismeretlen mező és rossz típus: kimarad, az alapérték marad.
        restored = options_from_dict({**good, "evil": 1, "embed_metadata": "igen", "start": True})
        self.assertTrue(restored.embed_metadata)
        self.assertIsNone(restored.start)
        # Már nem létező elemzésfájlra nem hivatkozik.
        self.assertEqual(options_from_dict({**good, "info_json": "C:/nincs/ilyen.json"}).info_json, "")


class QueuePersistenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.dest = self.tmp.name
        self.file = Path(self.tmp.name) / "queue.json"

    def tearDown(self):
        self.tmp.cleanup()

    def manager(self) -> DownloadManager:
        manager = DownloadManager(1)
        manager.queue_file = self.file
        manager.paused = True          # a tesztben semmi ne induljon el valójában
        return manager

    def test_save_and_restore_unfinished_jobs(self):
        first = self.manager()
        waiting = first.add(options(self.dest, title="Várakozó"), "Várakozó")
        failed = first.add(options(self.dest, mode="audio"), "Hibás")
        done = first.add(options(self.dest), "Kész")
        cancelled = first.add(options(self.dest), "Megszakított")
        failed.status, failed.error, failed.details = "error", FriendlyError("Nem érhető el", "Magyarázat"), "napló"
        done.status = "done"
        cancelled.status = "cancelled"
        self.assertTrue(first.save_queue())
        saved = json.loads(self.file.read_text(encoding="utf-8"))
        self.assertEqual([e["title"] for e in saved["jobs"]], ["Várakozó", "Hibás"])

        second = self.manager()
        second.paused = False
        started = []
        with patch.object(DownloadManager, "_start", lambda _self, job: started.append(job)):
            self.assertEqual(second.restore_queue(), 1)
        self.assertTrue(second.paused)          # a visszatöltött letöltés nem indul magától
        self.assertEqual(started, [])
        titles = {j.title: j for j in second.jobs}
        self.assertEqual(set(titles), {"Várakozó", "Hibás"})
        restored = titles["Várakozó"]
        self.assertEqual((restored.status, restored.key, restored.restored), ("queued", waiting.key, True))
        self.assertEqual(restored.options, waiting.options)
        self.assertIn("előző alkalomról", restored.status_line())
        error_job = titles["Hibás"]
        self.assertEqual((error_job.status, error_job.error.title, error_job.details), ("error", "Nem érhető el", "napló"))

    def test_discard_removes_restored_jobs_and_their_files(self):
        first = self.manager()
        job = first.add(options(self.dest), "Várakozó")
        work = job_workdir(Path(self.dest), job.key)
        work.mkdir(parents=True)
        (work / "video.part").write_bytes(b"x")
        first.save_queue()
        second = self.manager()
        second.restore_queue()
        second.discard_restored()
        self.assertEqual(second.jobs, [])
        self.assertFalse(self.file.exists())
        deadline = time.time() + 5
        while work.exists() and time.time() < deadline:
            time.sleep(0.05)
        self.assertFalse(work.exists())

    def test_shutdown_keeps_partial_files_only_for_saved_jobs(self):
        manager = self.manager()
        kept = manager.add(options(self.dest), "Megmarad")
        dropped = manager.add(options(self.dest), "Megszakított")
        dropped.status = "cancelled"
        for job in (kept, dropped):
            job_workdir(Path(self.dest), job.key).mkdir(parents=True)
        manager.shutdown()
        self.assertTrue(job_workdir(Path(self.dest), kept.key).exists())
        self.assertFalse(job_workdir(Path(self.dest), dropped.key).exists())
        self.assertEqual(len(json.loads(self.file.read_text(encoding="utf-8"))["jobs"]), 1)
        # Mentés nélkül (pl. írásvédett adatmappa) a régi viselkedés marad: minden ideiglenes fájl törlődik.
        manager.queue_file = None
        manager.shutdown()
        self.assertFalse((Path(self.dest) / TEMP_DIR_NAME).exists())

    def test_broken_file_and_foreign_info_json_are_ignored(self):
        self.file.write_text("{ez nem json", encoding="utf-8")
        self.assertEqual(self.manager().restore_queue(), 0)
        info_dir = data_dir() / "cache" / "info"
        info_dir.mkdir(parents=True, exist_ok=True)
        own = info_dir / "teszt-elemzes.json"
        own.write_text("{}", encoding="utf-8")
        foreign = Path(self.tmp.name) / "idegen.json"
        foreign.write_text("{}", encoding="utf-8")
        old = info_dir / "regi-elemzes.json"
        old.write_text("{}", encoding="utf-8")
        os.utime(old, (time.time() - 6 * 3600, time.time() - 6 * 3600))
        entries = [{"title": name, "key": "zzz", "status": "queued",
                    "options": options_to_dict(options(self.dest, info_json=str(path)))}
                   for name, path in (("saját", own), ("idegen", foreign), ("régi", old))]
        entries.append({"title": "rossz", "options": {"url": "nem link", "dest": self.dest}})
        entries.append("nem szótár")
        self.file.write_text(json.dumps({"version": 1, "jobs": entries}), encoding="utf-8")
        manager = self.manager()
        self.assertEqual(manager.restore_queue(), 3)
        infos = {j.title: j.options.info_json for j in manager.jobs}
        self.assertEqual(infos, {"saját": str(own), "idegen": "", "régi": ""})
        self.assertTrue(all(len(j.key) == 8 for j in manager.jobs))   # a hibás kulcs helyett új
        own.unlink()
        old.unlink()


class RestoredBannerTest(unittest.TestCase):
    def test_banner_continue_and_discard(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "queue.json"
            saver = DownloadManager(1)
            saver.queue_file = file
            saver.paused = True
            saver.add(options(tmp), "Első")
            saver.add(options(tmp), "Második")
            saver.save_queue()

            started = []

            def fake_start(_self, job):
                started.append(job.title)
                job.status = "running"

            with patch.object(DownloadManager, "_start", fake_start):
                for choice in ("resume", "discard"):
                    manager = DownloadManager(1)
                    manager.queue_file = file
                    panel = QueuePanel(manager)
                    panel.resize(420, 600)
                    panel.show()
                    QTest.qWaitForWindowExposed(panel)
                    panel.show_restored(manager.restore_queue())
                    self.assertTrue(panel.restored.isVisible())
                    self.assertTrue(panel.pause.isChecked())
                    self.assertIn("2 letöltés", panel.restored.message.text())
                    if choice == "resume":
                        panel.resume_restored()
                        self.assertEqual(started, ["Első"])   # egyszerre egy letöltés fut
                        self.assertFalse(manager.paused)
                    else:
                        panel.discard_restored()
                        self.assertEqual(manager.jobs, [])
                        self.assertFalse(file.exists())
                    self.assertFalse(panel.restored.isVisible())
                    panel.close()
                    panel.deleteLater()
                    app.processEvents()

    def test_main_window_restores_on_start(self):
        from ytstudio.ui.main_window import MainWindow
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "queue.json"
            saver = DownloadManager(1)
            saver.queue_file = file
            saver.paused = True
            saver.add(options(tmp), "Félbemaradt")
            saver.save_queue()
            settings = Settings(destination=tmp)
            settings.save = lambda: True
            window = MainWindow(settings)
            with patch("ytstudio.ui.queue.queue_path", lambda: file):
                window.restore_queue()
            self.assertEqual([j.title for j in window.manager.jobs], ["Félbemaradt"])
            self.assertFalse(window.queue.restored.isHidden())
            window.manager.jobs.clear()
            window.manager.queue_file = None
            window.deleteLater()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
