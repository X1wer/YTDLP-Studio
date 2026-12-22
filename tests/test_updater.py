import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import _support  # noqa: F401
from _support import bin_tool

from ytstudio import updater
from ytstudio.updater import Release

GOOD_URL = "https://github.com/yt-dlp/yt-dlp/releases/download/2026.10.26/yt-dlp.exe"


def release(sha="a" * 64, sums=None, url=GOOD_URL):
    return Release("stable", "2026.10.26", "2026-10-26", url, "yt-dlp.exe", sha, sums)


class UpdaterTest(unittest.TestCase):
    def test_parse_release_rejects_foreign_download(self):
        raw = {"tag_name": "1", "assets": [{"name": "yt-dlp.exe", "browser_download_url": "https://evil.example/yt-dlp.exe"}]}
        with self.assertRaises(RuntimeError):
            updater.parse_release(raw, "stable")
        raw["assets"][0]["browser_download_url"] = GOOD_URL
        raw["assets"][0]["digest"] = "sha256:" + "B" * 64
        self.assertEqual(updater.parse_release(raw, "stable").sha256, "b" * 64)

    def test_checksum_sources_must_agree(self):
        sums = ("1" * 64 + "  yt-dlp.exe\n").encode()
        with patch("ytstudio.updater._get_bytes", return_value=sums):
            self.assertEqual(updater.expected_checksum(release(None, "https://github.com/x/SHA2-256SUMS")), "1" * 64)
            with self.assertRaises(RuntimeError):
                updater.expected_checksum(release("2" * 64, "https://github.com/x/SHA2-256SUMS"))
        with self.assertRaises(RuntimeError):
            updater.expected_checksum(release(None, None))

    def test_version_compare(self):
        self.assertTrue(updater.is_newer("2026.11.04.232659", "2026.10.26"))
        self.assertFalse(updater.is_newer("2026.10.26", "2026.10.26"))
        self.assertTrue(updater.is_newer("2026.10.26", ""))

    def test_install_backup_and_rollback(self):
        with TemporaryDirectory() as d:
            exe = Path(d) / "yt-dlp.exe"
            exe.write_bytes(b"OLD")

            def fake_download(url, dest, sha, notify, limit=0):
                dest.write_bytes(b"NEW")

            with patch("ytstudio.updater._download_verified", side_effect=fake_download), \
                    patch("ytstudio.updater._run_version", return_value="2026.10.26"):
                self.assertEqual(updater.install_release(release(), exe, "2025.01.01"), "2026.10.26")
            self.assertEqual(exe.read_bytes(), b"NEW")
            self.assertEqual(updater.backup_path(exe).read_bytes(), b"OLD")
            self.assertEqual(updater.backup_version(exe), "2025.01.01")

            # Hibás új verzió: automatikus visszaállítás az előzőre.
            calls = {"n": 0}

            def flaky(path):
                calls["n"] += 1
                if calls["n"] == 2:
                    raise RuntimeError("nem indul")
                return "x"

            with patch("ytstudio.updater._download_verified", side_effect=lambda u, dest, s, n, limit=0: dest.write_bytes(b"BROKEN")), \
                    patch("ytstudio.updater._run_version", side_effect=flaky):
                with self.assertRaises(RuntimeError):
                    updater.install_release(release(), exe, "2026.10.26")
            self.assertEqual(exe.read_bytes(), b"NEW")
            self.assertFalse(exe.with_name("yt-dlp.exe.download").exists())

            # Kézi visszaállítás: a mentett verzió és a jelenlegi helyet cserél.
            with patch("ytstudio.updater._run_version", return_value="v"):
                updater.restore_backup(exe)
            self.assertEqual(exe.read_bytes(), b"OLD")
            self.assertEqual(updater.backup_path(exe).read_bytes(), b"NEW")


FF = "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download"
DENO = "https://github.com/denoland/deno/releases/download/v2.9.9"


def ff_release(tag, build, url_base=FF, extra=()):
    name = f"ffmpeg-N-{build}-gabc123-win64-gpl.zip"
    return {"tag_name": tag, "published_at": "2026-12-21T12:45:20Z", "html_url": "https://github.com/x",
            "assets": [{"name": f"ffmpeg-N-{build}-gabc123-win64-gpl-shared.zip", "browser_download_url": f"{url_base}/{tag}/s.zip"},
                       {"name": name, "browser_download_url": f"{url_base}/{tag}/{name}", "size": 206_000_000,
                        "digest": "sha256:" + "c" * 64},
                       {"name": "checksums.sha256", "browser_download_url": f"{url_base}/{tag}/checksums.sha256"},
                       *extra]}


def make_zip(path: Path, members: dict[str, bytes]) -> None:
    import zipfile
    with zipfile.ZipFile(path, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)


class ComponentReleaseTest(unittest.TestCase):
    def test_deno_release(self):
        raw = {"tag_name": "v2.9.9", "published_at": "2026-12-09T10:38:30Z", "assets": [
            {"name": "deno-x86_64-pc-windows-msvc.zip", "browser_download_url": f"{DENO}/deno-x86_64-pc-windows-msvc.zip",
             "size": 44_360_302, "digest": "sha256:" + "E" * 64},
            {"name": "deno-x86_64-pc-windows-msvc.zip.sha256sum",
             "browser_download_url": f"{DENO}/deno-x86_64-pc-windows-msvc.zip.sha256sum"}]}
        rel = updater.parse_deno_release(raw)
        self.assertEqual((rel.component, rel.version, rel.sha256), ("deno", "2.9.9", "e" * 64))
        self.assertTrue(rel.checksum_url.endswith(".zip.sha256sum"))
        # Idegen helyről jövő ellenőrzőösszeg-fájlt nem használ; idegen letöltési címet elutasít.
        raw["assets"][1]["browser_download_url"] = "https://evil.example/sum"
        self.assertIsNone(updater.parse_deno_release(raw).checksum_url)
        raw["assets"][0]["browser_download_url"] = "https://evil.example/deno.zip"
        with self.assertRaises(RuntimeError):
            updater.parse_deno_release(raw)

    def test_ffmpeg_release_picks_newest_daily_build(self):
        latest = {"tag_name": "latest", "assets": [{"name": "ffmpeg-master-latest-win64-gpl.zip",
                                                    "browser_download_url": f"{FF}/latest/x.zip"}]}
        raws = [latest, ff_release("autobuild-2026-12-20-12-53", 130490), ff_release("autobuild-2026-12-21-12-44", 130505),
                {"tag_name": "autobuild-x", "draft": True, "assets": ff_release("t", 999999)["assets"]}]
        rel = updater.parse_ffmpeg_releases(raws)
        self.assertEqual((rel.component, rel.version, rel.tag), ("ffmpeg", "N-130505-gabc123", "autobuild-2026-12-21-12-44"))
        self.assertEqual(rel.asset_name, "ffmpeg-N-130505-gabc123-win64-gpl.zip")
        self.assertEqual(rel.sha256, "c" * 64)
        self.assertTrue(rel.checksum_url.endswith("/checksums.sha256"))
        # A tároló régi neve alatti cím is hivatalos; egy idegen nem.
        old = updater.parse_ffmpeg_releases([ff_release("autobuild-1", 5, "https://github.com/BtbN/FFmpeg-Builds/releases/download")])
        self.assertEqual(old.version, "N-5-gabc123")
        with self.assertRaises(RuntimeError):
            updater.parse_ffmpeg_releases([ff_release("autobuild-1", 5, "https://github.com/evil/FFmpeg-Builds/releases/download")])
        with self.assertRaises(RuntimeError):
            updater.parse_ffmpeg_releases([latest])

    def test_checksum_list_formats(self):
        sums = ("8" * 64 + "  ffmpeg-N-1-gabc-win64-gpl-shared.zip\n" + "9" * 64 + "  ffmpeg-N-1-gabc-win64-gpl.zip\n")
        self.assertEqual(updater.parse_checksums(sums, "ffmpeg-N-1-gabc-win64-gpl.zip"), "9" * 64)
        deno = ("\r\nAlgorithm : SHA256\r\nHash      : " + "EF" * 32 +
                "\r\nPath      : C:\\a\\deno\\deno\\target\\release\\deno-x86_64-pc-windows-msvc.zip\r\n\r\n")
        self.assertEqual(updater.parse_checksums(deno, "deno-x86_64-pc-windows-msvc.zip"), "ef" * 32)
        self.assertIsNone(updater.parse_checksums(deno, "deno.exe"))
        md5 = "Algorithm : MD5\nHash      : " + "A" * 64 + "\nPath      : C:\\x\\deno.zip\n"
        self.assertIsNone(updater.parse_checksums(md5, "deno.zip"))

    def test_versions_and_weekly_schedule(self):
        from datetime import date
        rel = updater.parse_ffmpeg_releases([ff_release("autobuild-1", 130505)])
        self.assertTrue(updater.update_available(rel, "N-128691-gcc583787bb-20261108"))
        self.assertFalse(updater.update_available(rel, "N-130505-g065ec55e1d-20261221"))
        self.assertTrue(updater.update_available(rel, ""))          # hiányzik: telepíthető
        self.assertTrue(updater.update_available(rel, "7.1-full_build-www.gyan.dev"))
        deno = updater.Release("stable", "v2.10.0", "", "u", "a", None, None, component="deno", version="2.10.0")
        self.assertTrue(updater.update_available(deno, "2.9.9"))
        self.assertFalse(updater.update_available(deno, "2.10.0"))
        self.assertEqual(updater.parse_tool_version("ffmpeg", "ffmpeg version N-130505-g065ec55e1d-20261221 Copyright"),
                         "N-130505-g065ec55e1d-20261221")
        self.assertEqual(updater.parse_tool_version("deno", "deno 2.9.9 (stable, release, x86_64)\nv8 14"), "2.9.9")
        today = date(2026, 12, 22)
        self.assertTrue(updater.update_check_due("", today))
        self.assertTrue(updater.update_check_due("hibás", today))
        self.assertFalse(updater.update_check_due("2026-12-22", today))
        self.assertFalse(updater.update_check_due("2026-12-16", today))
        self.assertTrue(updater.update_check_due("2026-12-15", today))
        self.assertTrue(updater.update_check_due("2027-01-05", today))   # átállított óra

    def test_extract_only_requested_files(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            archive = root / "p.zip"
            make_zip(archive, {"ffmpeg-N-1/bin/ffmpeg.exe": b"FF", "ffmpeg-N-1/bin/ffprobe.exe": b"FP",
                               "ffmpeg-N-1/bin/ffplay.exe": b"PL", "../../kint.exe": b"X"})
            out = root / "out"
            out.mkdir()
            found = updater._extract_members(archive, ("ffmpeg.exe", "ffprobe.exe"), out)
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["ffmpeg.exe", "ffprobe.exe"])
            self.assertEqual(found["ffprobe.exe"].read_bytes(), b"FP")
            self.assertFalse((root / "kint.exe").exists())
            with self.assertRaises(RuntimeError):
                updater._extract_members(archive, ("ffmpeg.exe", "nincs.exe"), out)
            with self.assertRaises(RuntimeError):
                updater._extract_members(archive, ("ffmpeg.exe",), out, limit=1)
            (root / "rossz.zip").write_bytes(b"nem zip")
            with self.assertRaises(RuntimeError):
                updater._extract_members(root / "rossz.zip", ("ffmpeg.exe",), out)


class ComponentInstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.bin = Path(self.tmp.name) / "bin"
        self.bin.mkdir()
        (self.bin / "ffmpeg.exe").write_bytes(b"OLD-FF")
        (self.bin / "ffprobe.exe").write_bytes(b"OLD-FP")
        self.release = updater.parse_ffmpeg_releases([ff_release("autobuild-1", 130505)])

    def tearDown(self):
        self.tmp.cleanup()

    def fake_download(self, payload):
        def download(url, dest, sha, notify, limit=0):
            make_zip(dest, payload)
        return download

    def install(self, payload, run_version=lambda *a: "N-130505-gabc123-20261221", smoke=lambda *a: None):
        with patch("ytstudio.updater.expected_checksum", return_value="c" * 64), \
                patch("ytstudio.updater._download_verified", side_effect=self.fake_download(payload)), \
                patch("ytstudio.updater._run_version", side_effect=run_version), \
                patch("ytstudio.updater._smoke_test", side_effect=smoke):
            return updater.install_component(self.release, self.bin, "N-128691-gcc583787bb-20261108")

    def test_ffmpeg_and_ffprobe_change_together_with_backup(self):
        version = self.install({"x/bin/ffmpeg.exe": b"NEW-FF", "x/bin/ffprobe.exe": b"NEW-FP"})
        self.assertEqual(version, "N-130505-gabc123-20261221")
        self.assertEqual((self.bin / "ffmpeg.exe").read_bytes(), b"NEW-FF")
        self.assertEqual((self.bin / "ffprobe.exe").read_bytes(), b"NEW-FP")
        self.assertEqual((self.bin / "ffmpeg.exe.bak").read_bytes(), b"OLD-FF")
        self.assertEqual((self.bin / "ffprobe.exe.bak").read_bytes(), b"OLD-FP")
        self.assertTrue(updater.has_backup("ffmpeg", self.bin))
        self.assertEqual(updater.component_backup_version("ffmpeg", self.bin), "N-128691-gcc583787bb-20261108")
        self.assertEqual(sorted(p.name for p in self.bin.iterdir()),
                         ["ffmpeg.exe", "ffmpeg.exe.bak", "ffmpeg.exe.bak.version", "ffprobe.exe", "ffprobe.exe.bak"])
        # Visszaállítás: mindkét fájl együtt cserél helyet a mentéssel.
        with patch("ytstudio.updater._run_version", return_value="N-128691"):
            updater.restore_component("ffmpeg", self.bin)
        self.assertEqual((self.bin / "ffmpeg.exe").read_bytes(), b"OLD-FF")
        self.assertEqual((self.bin / "ffprobe.exe").read_bytes(), b"OLD-FP")
        self.assertEqual((self.bin / "ffprobe.exe.bak").read_bytes(), b"NEW-FP")

    def test_failed_test_run_keeps_old_files(self):
        def broken_smoke(*_args):
            raise RuntimeError("a próba nem sikerült")
        with self.assertRaises(RuntimeError):
            self.install({"x/bin/ffmpeg.exe": b"NEW-FF", "x/bin/ffprobe.exe": b"NEW-FP"}, smoke=broken_smoke)
        self.assertEqual((self.bin / "ffmpeg.exe").read_bytes(), b"OLD-FF")
        self.assertEqual(sorted(p.name for p in self.bin.iterdir()), ["ffmpeg.exe", "ffprobe.exe"])

    def test_failure_after_swap_restores_both_files(self):
        calls = {"n": 0}

        def version(path, tool="yt-dlp"):
            calls["n"] += 1
            if calls["n"] == 3:        # az új fájlok próbája után, a cserét követő ellenőrzés
                raise RuntimeError("nem indul")
            return "N-130505"
        with self.assertRaises(RuntimeError):
            self.install({"x/bin/ffmpeg.exe": b"NEW-FF", "x/bin/ffprobe.exe": b"NEW-FP"}, run_version=version)
        self.assertEqual((self.bin / "ffmpeg.exe").read_bytes(), b"OLD-FF")
        self.assertEqual((self.bin / "ffprobe.exe").read_bytes(), b"OLD-FP")
        self.assertFalse(updater.has_backup("ffmpeg", self.bin))
        self.assertEqual(sorted(p.name for p in self.bin.iterdir()), ["ffmpeg.exe", "ffprobe.exe"])

    def test_package_without_ffprobe_is_refused(self):
        with self.assertRaises(RuntimeError):
            self.install({"x/bin/ffmpeg.exe": b"NEW-FF"})
        self.assertEqual((self.bin / "ffmpeg.exe").read_bytes(), b"OLD-FF")

    def test_not_enough_space_stops_before_download(self):
        from collections import namedtuple
        usage = namedtuple("usage", "total used free")(10**9, 10**9, 10_000_000)
        with patch("ytstudio.updater.shutil.disk_usage", return_value=usage), \
                patch("ytstudio.updater.expected_checksum", return_value="c" * 64), \
                patch("ytstudio.updater._download_verified") as download:
            with self.assertRaises(RuntimeError):
                updater.install_component(self.release, self.bin)
        download.assert_not_called()

    def test_fetch_all_reports_errors_per_component(self):
        def fetch(key, channel="stable"):
            if key == "deno":
                raise OSError("getaddrinfo failed")
            return self.release
        with patch("ytstudio.updater.fetch_component", side_effect=fetch):
            result = updater.fetch_all()
        self.assertEqual(list(result), ["yt-dlp", "deno", "ffmpeg"])
        self.assertIsInstance(result["deno"], OSError)
        self.assertIs(result["ffmpeg"], self.release)


@unittest.skipUnless(bin_tool("ffmpeg") and bin_tool("ffprobe") and bin_tool("deno"), "a bin\\ eszközei hiányoznak")
class SmokeTestWithRealTools(unittest.TestCase):
    """A csere előtti próba parancsai a valódi FFmpeggel és Denóval (hálózat nélkül, pár másodperc)."""

    def test_smoke_commands_work(self):
        with TemporaryDirectory() as d:
            updater._smoke_test("ffmpeg", {"ffmpeg.exe": bin_tool("ffmpeg"), "ffprobe.exe": bin_tool("ffprobe")}, Path(d))
            self.assertTrue((Path(d) / "proba.mp4").stat().st_size > 0)
            updater._smoke_test("deno", {"deno.exe": bin_tool("deno")}, Path(d))
            self.assertTrue(updater._run_version(bin_tool("ffprobe"), "ffprobe").startswith("N-"))

    def test_smoke_test_detects_broken_tool(self):
        with TemporaryDirectory() as d:
            # Az ffprobe helyén az ffmpeg: a próbafájlok visszaolvasása elbukik.
            with self.assertRaises(RuntimeError):
                updater._smoke_test("ffmpeg", {"ffmpeg.exe": bin_tool("ffmpeg"), "ffprobe.exe": bin_tool("ffmpeg")}, Path(d))


if __name__ == "__main__":
    unittest.main()
