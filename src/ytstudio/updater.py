"""Az összetevők ellenőrzött frissítése a hivatalos GitHub-kiadásokból.

* yt-dlp: csatornák stable (yt-dlp/yt-dlp) és nightly (yt-dlp/yt-dlp-nightly-builds); egyetlen EXE.
* Deno: a denoland/deno legújabb kiadása; a ZIP-ből a ``deno.exe``.
* FFmpeg: az FFmpeg-Builds (korábban BtbN/FFmpeg-Builds) legújabb napi buildje, ugyanaz a ``win64-gpl``
  változat, ami a csomagban van; a ZIP-ből az ``ffmpeg.exe`` és az ``ffprobe.exe`` – a kettő mindig együtt
  cserélődik.
* Integritás: SHA-256 a GitHub API ``digest`` mezőjéből és/vagy a kiadás hivatalos ellenőrzőösszeg-fájljából;
  ha mindkettő elérhető, egyezniük kell. Csak a hivatalos tárolók letöltési címeiről tölt.
* Csere előtt próba: az új változat elindul-e (FFmpeg: rövid próbavideó és -hang készítése, visszaolvasása;
  Deno: egy kis program). Ha bármi nem sikerül, a régi változat marad.
* Biztonsági mentés: a korábbi fájlok ``.bak`` néven megmaradnak (egy előző verzió); hibás csere után
  automatikusan, később kézzel is visszaállíthatók.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

from .i18n import tr
from . import APP_REPO, __version__
from .core import fmt_size

CHANNELS = {
    "stable": "yt-dlp/yt-dlp",
    "nightly": "yt-dlp/yt-dlp-nightly-builds",
}
ASSET = "yt-dlp.exe"
DENO_REPO = "denoland/deno"
DENO_ASSET = "deno-x86_64-pc-windows-msvc.zip"
# Az FFmpeg-Builds tároló 2026-ban a BtbN felhasználótól saját szervezetbe költözött (azonos tárolóazonosító);
# a régi név alatti letöltési címet is elfogadjuk.
FFMPEG_REPO = "FFmpeg-Builds/FFmpeg-Builds"
FFMPEG_OLD_REPO = "BtbN/FFmpeg-Builds"
FFMPEG_ASSET = re.compile(r"ffmpeg-(N-(\d+)-g[0-9a-f]+)-win64-gpl\.zip")
FFMPEG_SUMS = "checksums.sha256"
UA = f"YTDLPStudio/{__version__} (+https://github.com/yt-dlp/yt-dlp)"

_ALLOWED = {
    "yt-dlp": tuple(f"https://github.com/{repo}/releases/download/" for repo in CHANNELS.values()),
    "deno": (f"https://github.com/{DENO_REPO}/releases/download/",),
    "ffmpeg": tuple(f"https://github.com/{repo}/releases/download/" for repo in (FFMPEG_REPO, FFMPEG_OLD_REPO)),
}
_ALLOWED_DOWNLOAD_PREFIXES = tuple(prefix for prefixes in _ALLOWED.values() for prefix in prefixes)
_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
_HEX64 = re.compile(r"[0-9a-fA-F]{64}")

# A hetente egyszeri, magától induló frissítéskeresés gyakorisága.
CHECK_INTERVAL_DAYS = 7


@dataclass(frozen=True)
class Component:
    key: str
    name: str
    files: tuple[str, ...]      # a bin\ mappában; az első a fő fájl (ennek verzióját mutatjuk)
    download_limit: int


COMPONENTS = {
    "yt-dlp": Component("yt-dlp", "yt-dlp", ("yt-dlp.exe",), 300_000_000),
    "deno": Component("deno", "Deno", ("deno.exe",), 300_000_000),
    "ffmpeg": Component("ffmpeg", "FFmpeg", ("ffmpeg.exe", "ffprobe.exe"), 700_000_000),
}
# Frissítési sorrend: a leggyakrabban szükséges (és legkisebb) előre.
ORDER = ("yt-dlp", "deno", "ffmpeg")
_VERSION_FLAGS = {"yt-dlp": "--version", "deno": "--version", "ffmpeg": "-version", "ffprobe": "-version"}


@dataclass(frozen=True)
class Release:
    channel: str
    tag: str
    date: str
    asset_url: str
    asset_name: str
    sha256: str | None
    checksum_url: str | None
    size: int = 0
    page_url: str = ""
    component: str = "yt-dlp"
    version: str = ""           # összehasonlítható verzió (yt-dlp: a címke; Deno: 2.9.9; FFmpeg: N-130505-g…)

    @property
    def display_version(self) -> str:
        return self.version or self.tag


# --------------------------------------------------------------------------- #
# Hálózat
# --------------------------------------------------------------------------- #

def _get_bytes(url: str, limit: int) -> bytes:
    if not url.startswith("https://"):
        raise ValueError(tr("Csak HTTPS-kapcsolat támogatott."))
    request = Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with urlopen(request, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(tr("A válasz meghaladta a megengedett méretet."))
    return data


def _get_json(url: str, limit: int = 3_000_000):
    return json.loads(_get_bytes(url, limit).decode("utf-8"))


def _digest(asset: dict) -> str | None:
    digest = str(asset.get("digest") or "")
    return digest[7:].lower() if re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest) else None


def _checksum_asset_url(assets: list, names: tuple[str, ...], component: str) -> str | None:
    """A kiadás ellenőrzőösszeg-fájlja – csak ha a hivatalos letöltési helyről jön."""
    asset = next((a for a in assets if a.get("name") in names), None)
    url = str(asset.get("browser_download_url") or "") if asset else ""
    return url if url.startswith(_ALLOWED[component]) else None


# --------------------------------------------------------------------------- #
# Kiadások értelmezése
# --------------------------------------------------------------------------- #

def parse_release(raw: dict, channel: str) -> Release:
    """yt-dlp-kiadás."""
    assets = raw.get("assets") or []
    exe = next((a for a in assets if a.get("name") == ASSET), None)
    if not exe:
        raise RuntimeError(tr("A hivatalos kiadás nem tartalmaz yt-dlp.exe fájlt."))
    url = str(exe.get("browser_download_url") or "")
    if not url.startswith(_ALLOWED["yt-dlp"]):
        raise RuntimeError(tr("A letöltési cím nem a hivatalos yt-dlp kiadási oldalra mutat."))
    tag = str(raw.get("tag_name") or "?")
    return Release(channel, tag, str(raw.get("published_at") or "")[:10],
                   url, ASSET, _digest(exe), _checksum_asset_url(assets, ("SHA2-256SUMS", "SHA2-256SUMS.txt"), "yt-dlp"),
                   int(exe.get("size") or 0), str(raw.get("html_url") or ""), "yt-dlp", tag)


def parse_deno_release(raw: dict) -> Release:
    assets = raw.get("assets") or []
    archive = next((a for a in assets if a.get("name") == DENO_ASSET), None)
    if not archive:
        raise RuntimeError(tr("A hivatalos Deno-kiadás nem tartalmaz Windows-csomagot."))
    url = str(archive.get("browser_download_url") or "")
    if not url.startswith(_ALLOWED["deno"]):
        raise RuntimeError(tr("A letöltési cím nem a hivatalos Deno kiadási oldalra mutat."))
    tag = str(raw.get("tag_name") or "?")
    return Release("stable", tag, str(raw.get("published_at") or "")[:10], url, DENO_ASSET, _digest(archive),
                   _checksum_asset_url(assets, (DENO_ASSET + ".sha256sum",), "deno"),
                   int(archive.get("size") or 0), str(raw.get("html_url") or ""), "deno", tag.lstrip("v"))


def parse_ffmpeg_releases(raws: list) -> Release:
    """A legújabb napi FFmpeg-build (``autobuild-…`` kiadás, ``ffmpeg-N-<szám>-g<hash>-win64-gpl.zip``)."""
    best: tuple[int, Release] | None = None
    for raw in raws if isinstance(raws, list) else []:
        if not isinstance(raw, dict) or raw.get("draft") or raw.get("prerelease"):
            continue
        tag = str(raw.get("tag_name") or "")
        if not tag.startswith("autobuild-"):
            continue
        assets = raw.get("assets") or []
        for asset in assets:
            found = FFMPEG_ASSET.fullmatch(str(asset.get("name") or ""))
            if not found:
                continue
            url = str(asset.get("browser_download_url") or "")
            if not url.startswith(_ALLOWED["ffmpeg"]):
                raise RuntimeError(tr("A letöltési cím nem a hivatalos FFmpeg-Builds kiadási oldalra mutat."))
            build = int(found.group(2))
            if best is None or build > best[0]:
                best = (build, Release("master", tag, str(raw.get("published_at") or "")[:10], url,
                                       found.group(0), _digest(asset),
                                       _checksum_asset_url(assets, (FFMPEG_SUMS,), "ffmpeg"),
                                       int(asset.get("size") or 0), str(raw.get("html_url") or ""),
                                       "ffmpeg", found.group(1)))
            break
    if best is None:
        raise RuntimeError(tr("Nem található megfelelő FFmpeg-kiadás."))
    return best[1]


def fetch_latest(channel: str = "stable") -> Release:
    """A yt-dlp legújabb kiadása a választott csatornán."""
    if channel not in CHANNELS:
        raise ValueError(tr("Ismeretlen frissítési csatorna."))
    return parse_release(_get_json(f"https://api.github.com/repos/{CHANNELS[channel]}/releases/latest"), channel)


def fetch_component(key: str, channel: str = "stable") -> Release:
    if key == "yt-dlp":
        return fetch_latest(channel)
    if key == "deno":
        return parse_deno_release(_get_json(f"https://api.github.com/repos/{DENO_REPO}/releases/latest"))
    if key == "ffmpeg":
        return parse_ffmpeg_releases(_get_json(f"https://api.github.com/repos/{FFMPEG_REPO}/releases?per_page=6",
                                               10_000_000))
    raise ValueError(tr("Ismeretlen összetevő."))


def fetch_all(channel: str = "stable") -> dict[str, Release | Exception]:
    """Mindhárom összetevő legújabb kiadása; ami nem kérdezhető le, annál a hiba áll."""
    result: dict[str, Release | Exception] = {}
    for key in ORDER:
        try:
            result[key] = fetch_component(key, channel)
        except Exception as exc:  # noqa: BLE001 - a többi összetevő ettől még ellenőrizhető
            result[key] = exc
    return result


# --------------------------------------------------------------------------- #
# Verziók
# --------------------------------------------------------------------------- #

def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", version or ""))


def is_newer(candidate: str, current: str) -> bool:
    if not current or not version_key(current):
        return True
    return version_key(candidate) > version_key(current)


def ffmpeg_build(version: str) -> int | None:
    """Az FFmpeg fejlesztői ágának sorszáma (``N-130505-g…`` → 130505)."""
    found = re.search(r"(?:^|[^\w])N-(\d+)", version or "")
    return int(found.group(1)) if found else None


def update_available(release: Release, current: str) -> bool:
    """Újabb-e a kiadás a telepítettnél (hiányzó vagy ismeretlen változatnál: igen)."""
    if release.component == "ffmpeg":
        new, old = ffmpeg_build(release.version), ffmpeg_build(current)
        if old is None:
            return True
        return new is not None and new > old
    return is_newer(release.version or release.tag, current)


def parse_tool_version(name: str, output: str) -> str:
    """Az eszköz ``--version`` / ``-version`` kimenetéből a verziószám."""
    lines = (output or "").strip().splitlines()
    if not lines:
        return ""
    first = lines[0].strip()
    if name in ("ffmpeg", "ffprobe"):
        found = re.search(r"version\s+(\S+)", first)
        return found.group(1) if found else first
    if name == "deno":
        found = re.search(r"deno\s+(\S+)", first)
        return found.group(1) if found else first
    return first


def update_check_due(last: str, today: date | None = None) -> bool:
    """Esedékes-e a magától induló, hetente egyszeri keresés (``last``: az utolsó sikeres, ISO-dátum)."""
    today = today or date.today()
    try:
        days = (today - date.fromisoformat(last)).days
    except (TypeError, ValueError):
        return True
    return not 0 <= days < CHECK_INTERVAL_DAYS  # jövőbeli dátum (átállított óra) esetén is esedékes


# --------------------------------------------------------------------------- #
# Ellenőrzőösszeg és letöltés
# --------------------------------------------------------------------------- #

def parse_checksums(text: str, name: str) -> str | None:
    """A ``name`` fájl SHA-256-ja egy ellenőrzőösszeg-listából.

    Két formátum: ``<hash>  [*]<név>`` (sha256sum, yt-dlp, FFmpeg-Builds) és a PowerShell
    ``Get-FileHash | Format-List`` kimenete (``Algorithm : SHA256`` / ``Hash : …`` / ``Path : …\\<név>``, Deno).
    """
    rows = (text or "").replace("\r", "").split("\n")
    for row in rows:
        found = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", row.strip())
        if found and found.group(2).strip() == name:
            return found.group(1).lower()
    algorithm, digest = "", None
    for row in rows:
        key, sep, value = row.partition(":")
        if not sep:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "algorithm":
            algorithm, digest = value.upper(), None
        elif key == "hash":
            digest = value.lower() if _HEX64.fullmatch(value) else None
        elif key == "path" and digest and algorithm in ("", "SHA256"):
            if re.split(r"[\\/]", value)[-1] == name:
                return digest
    return None


def expected_checksum(release: Release) -> str:
    """Hivatalos SHA-256; ha két forrás is van, egyezniük kell."""
    from_list = None
    if release.checksum_url:
        sums = _get_bytes(release.checksum_url, 1_000_000).decode("utf-8", errors="replace")
        from_list = parse_checksums(sums, release.asset_name)
    if release.sha256 and from_list and release.sha256 != from_list:
        raise RuntimeError(tr("A kiadás két hivatalos ellenőrzőösszege eltér; a frissítés megszakadt."))
    checksum = release.sha256 or from_list
    if not checksum:
        raise RuntimeError(tr("A kiadáshoz nem található hivatalos SHA-256 ellenőrzőösszeg; a frissítés megszakadt."))
    return checksum


def _download_verified(url: str, destination: Path, expected_sha: str, notify, limit: int = 300_000_000) -> None:
    if not url.startswith(_ALLOWED_DOWNLOAD_PREFIXES):
        raise ValueError(tr("Nem hivatalos GitHub-letöltési cím."))
    digest = hashlib.sha256()
    received = 0
    request = Request(url, headers={"User-Agent": UA})
    with urlopen(request, timeout=60) as response, destination.open("wb") as output:
        total = int(response.headers.get("Content-Length") or 0)
        last = -1
        while chunk := response.read(1024 * 256):
            received += len(chunk)
            if received > limit:
                raise RuntimeError(tr("A letöltött fájl mérete gyanúsan nagy; megszakítva."))
            output.write(chunk)
            digest.update(chunk)
            if total:
                percent = received * 100 // total
                if percent // 10 != last // 10:
                    last = percent
                    notify(tr("Letöltés: {percent}%").format(percent=percent))
    if digest.hexdigest().lower() != expected_sha.lower():
        destination.unlink(missing_ok=True)
        raise RuntimeError(tr("A letöltött fájl SHA-256 ellenőrzése sikertelen; a régi verzió marad."))
    notify(tr("SHA-256 ellenőrzés sikeres."))


def _check_free_space(directory: Path, download_size: int) -> None:
    """A csomag, a kibontott új fájlok és egy kis tartalék helye (a régi fájlok csak átneveződnek)."""
    need = download_size * 3 + 50_000_000
    try:
        free = shutil.disk_usage(directory).free
    except OSError:
        return
    if free < need:
        raise RuntimeError(tr("Nincs elég szabad hely a frissítéshez (kb. {need} kell, {free} szabad).").format(
            need=fmt_size(need), free=fmt_size(free)))


def _extract_members(archive: Path, names: tuple[str, ...], target_dir: Path, limit: int = 600_000_000) -> dict[str, Path]:
    """A ZIP-ből csak a név szerint kért fájlok, a mappaszerkezet nélkül (útvonal nem kerül ki a célmappából)."""
    found: dict[str, Path] = {}
    try:
        with zipfile.ZipFile(archive) as package:
            for info in package.infolist():
                base = info.filename.replace("\\", "/").rsplit("/", 1)[-1]
                if info.is_dir() or base not in names or base in found:
                    continue
                if info.file_size > limit:
                    raise RuntimeError(tr("A letöltött fájl mérete gyanúsan nagy; megszakítva."))
                out = target_dir / base
                written = 0
                with package.open(info) as source, out.open("wb") as output:
                    while chunk := source.read(1024 * 1024):
                        written += len(chunk)
                        if written > limit:
                            raise RuntimeError(tr("A letöltött fájl mérete gyanúsan nagy; megszakítva."))
                        output.write(chunk)
                found[base] = out
    except zipfile.BadZipFile as exc:
        raise RuntimeError(tr("A letöltött csomag sérült.")) from exc
    missing = [name for name in names if name not in found]
    if missing:
        raise RuntimeError(tr("A letöltött csomagból hiányzik: {files}").format(files=", ".join(missing)))
    return found


# --------------------------------------------------------------------------- #
# Futtatás és próba
# --------------------------------------------------------------------------- #

def _tool_of(file_name: str) -> str:
    return file_name.split(".", 1)[0]


def _run(command: list, *, cwd: Path | None = None, env: dict | None = None, timeout: int = 120):
    return subprocess.run([str(part) for part in command], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout, check=False, cwd=cwd, env=env,
                          creationflags=_NO_WINDOW)


def _run_version(exe: Path, tool: str = "yt-dlp") -> str:
    """Elindul-e a program, és mi a verziója."""
    name = COMPONENTS[tool].name if tool in COMPONENTS else tool
    try:
        process = _run([exe, _VERSION_FLAGS.get(tool, "--version")], timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(tr("A(z) {name} nem indul el megfelelően.").format(name=name)) from exc
    version = parse_tool_version(tool, process.stdout.decode(errors="replace"))
    if process.returncode != 0 or not version:
        raise RuntimeError(tr("A(z) {name} nem indul el megfelelően.").format(name=name))
    return version


def _smoke_test(key: str, files: dict[str, Path], workdir: Path, notify=lambda _: None) -> None:
    """Valódi kis feladat az új változattal, mielőtt a régi helyére kerül."""
    name = COMPONENTS[key].name
    failed = tr("Az új {name} próbája nem sikerült; a régi verzió marad.").format(name=name)

    def run_checked(command: list, **kwargs) -> str:
        try:
            process = _run(command, cwd=workdir, **kwargs)
        except (OSError, subprocess.SubprocessError) as exc:
            notify(f"{name}: {exc}")
            raise RuntimeError(failed) from exc
        if process.returncode != 0:
            notify(f"{name}: " + process.stderr.decode(errors="replace").strip()[-800:])
            raise RuntimeError(failed)
        return process.stdout.decode(errors="replace").strip()

    if key == "ffmpeg":
        video, audio = workdir / "proba.mp4", workdir / "proba.mp3"
        # Ugyanazok a kódolók, amiket a program használ (H.264, AAC, MP3), egy másodperces próbaanyagon.
        run_checked([files["ffmpeg.exe"], "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
                     "-f", "lavfi", "-i", "testsrc2=duration=1:size=160x90:rate=10",
                     "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                     "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                     "-shortest", video, "-map", "1:a", "-c:a", "libmp3lame", audio])
        for output in (video, audio):
            text = run_checked([files["ffprobe.exe"], "-v", "error", "-show_entries", "format=duration",
                                "-of", "default=noprint_wrappers=1:nokey=1", output])
            try:
                duration = float(text.splitlines()[0])
            except (IndexError, ValueError):
                duration = 0.0
            if not 0.5 <= duration <= 2.0:
                notify(f"{name}: {output.name} = {text!r}")
                raise RuntimeError(failed)
    elif key == "deno":
        env = os.environ.copy()
        env["DENO_DIR"] = str(workdir / "deno-cache")
        env["DENO_NO_UPDATE_CHECK"] = "1"
        if run_checked([files["deno.exe"], "eval", "console.log(6 * 7)"], env=env) != "42":
            raise RuntimeError(failed)


# --------------------------------------------------------------------------- #
# Telepítés, biztonsági mentés, visszaállítás
# --------------------------------------------------------------------------- #

def backup_path(exe_path: Path) -> Path:
    return exe_path.with_name(exe_path.name + ".bak")


def _version_file(exe_path: Path) -> Path:
    return backup_path(exe_path).with_suffix(".bak.version")


def backup_version(exe_path: Path) -> str:
    try:
        return _version_file(exe_path).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _swap_in(pairs: list[tuple[Path, Path]], verify, current_version: str) -> str:
    """Minden célfájl helyére az új kerül; utána ``verify()``. Hiba esetén mind visszaáll.

    Siker esetén a régi fájlok lesznek az új biztonsági mentés (a korábbi mentés csak ekkor cserélődik,
    így egy hibás frissítés nem törli).
    """
    moved: list[tuple[Path, Path, bool]] = []
    try:
        for target, new in pairs:
            rollback = target.with_name(target.name + ".rollback")
            rollback.unlink(missing_ok=True)
            had_old = target.exists()
            if had_old:
                os.replace(target, rollback)
            moved.append((target, rollback, had_old))
            os.replace(new, target)
        version = verify()
    except Exception:
        for target, rollback, had_old in reversed(moved):
            target.unlink(missing_ok=True)
            if had_old:
                os.replace(rollback, target)
        raise
    if any(had_old for _t, _r, had_old in moved):
        for target, rollback, had_old in moved:
            if had_old:
                os.replace(rollback, backup_path(target))
            else:  # hiányos mentés ne maradjon (a visszaállításhoz minden fájl kell)
                backup_path(target).unlink(missing_ok=True)
        _version_file(pairs[0][0]).write_text(current_version or "ismeretlen", encoding="utf-8")
    return version


def install_release(release: Release, exe_path: Path, current_version: str = "", notify=lambda _: None) -> str:
    """Telepíti a yt-dlp-kiadást; hiba esetén visszaállítja az előző verziót.

    Csak akkor hívható, ha egyetlen yt-dlp-folyamat sem fut.
    """
    expected = expected_checksum(release)
    exe_path.parent.mkdir(parents=True, exist_ok=True)
    temp = exe_path.with_name(exe_path.name + ".download")
    temp.unlink(missing_ok=True)
    try:
        notify(tr("Letöltés: yt-dlp {tag} ({channel})").format(tag=release.tag, channel=release.channel))
        _download_verified(release.asset_url, temp, expected, notify)
        _run_version(temp)
        version = _swap_in([(exe_path, temp)], lambda: _run_version(exe_path), current_version)
        notify(tr("Frissítés kész: {version}").format(version=version))
        return version
    finally:
        temp.unlink(missing_ok=True)


def install_component(release: Release, directory: Path, current_version: str = "", notify=lambda _: None) -> str:
    """Az összetevő telepítése a ``directory`` (``bin\\``) mappába; a régi változat ``.bak``-ként marad.

    Csak akkor hívható, ha az összetevőt egyetlen folyamat sem használja (nincs letöltés, elemzés).
    """
    if release.component == "yt-dlp":
        return install_release(release, directory / ASSET, current_version, notify)
    component = COMPONENTS[release.component]
    expected = expected_checksum(release)
    if release.size > component.download_limit:
        raise RuntimeError(tr("A letöltött fájl mérete gyanúsan nagy; megszakítva."))
    directory.mkdir(parents=True, exist_ok=True)
    _check_free_space(directory, release.size)
    # Ugyanazon a meghajtón, hogy a csere egyetlen átnevezés legyen.
    work = directory / f".update-{component.key}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    try:
        notify(tr("Letöltés: {name} {version} ({size})").format(
            name=component.name, version=release.display_version, size=fmt_size(release.size)))
        archive = work / release.asset_name
        _download_verified(release.asset_url, archive, expected, notify, component.download_limit)
        notify(tr("Kicsomagolás…"))
        new_files = _extract_members(archive, component.files, work)
        archive.unlink(missing_ok=True)
        notify(tr("Próba: {name}…").format(name=component.name))
        for file_name, path in new_files.items():
            _run_version(path, _tool_of(file_name))
        _smoke_test(component.key, new_files, work, notify)
        pairs = [(directory / file_name, new_files[file_name]) for file_name in component.files]
        version = _swap_in(pairs, lambda: _run_version(directory / component.files[0], component.key),
                           current_version)
        notify(tr("Frissítés kész: {name} {version}").format(name=component.name, version=version))
        return version
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _restore(targets: list[Path], tools: list[str], notify) -> str:
    backups = [backup_path(target) for target in targets]
    if not all(backup.is_file() for backup in backups):
        raise RuntimeError(tr("Nincs visszaállítható korábbi verzió."))
    for backup, tool in zip(backups, tools):
        _run_version(backup, tool)
    old_version = backup_version(targets[0])
    try:
        current = _run_version(targets[0], tools[0]) if targets[0].exists() else ""
    except Exception:  # noqa: BLE001 - a hibás jelenlegi verziót is cserélni kell
        current = tr("hibás")
    swapped: list[tuple[Path, Path, Path, bool]] = []
    try:
        for target, backup in zip(targets, backups):
            swap = target.with_name(target.name + ".swap")
            swap.unlink(missing_ok=True)
            had = target.exists()
            if had:
                os.replace(target, swap)
            swapped.append((target, backup, swap, had))
            os.replace(backup, target)
        version = _run_version(targets[0], tools[0])
    except Exception:
        for target, backup, swap, had in reversed(swapped):
            if target.exists() and not backup.exists():
                os.replace(target, backup)
            if had and swap.exists():
                os.replace(swap, target)
        raise
    for _target, backup, swap, had in swapped:
        if had:
            os.replace(swap, backup)
    if any(had for *_rest, had in swapped):
        _version_file(targets[0]).write_text(current or "ismeretlen", encoding="utf-8")
    notify(tr("Visszaállítva: {version}").format(version=version or old_version))
    return version


def restore_backup(exe_path: Path, notify=lambda _: None) -> str:
    """Visszaállítja az előző (biztonsági mentett) yt-dlp-t; a jelenlegi lesz a mentés."""
    return _restore([exe_path], ["yt-dlp"], notify)


def restore_component(key: str, directory: Path, notify=lambda _: None) -> str:
    """Az összetevő előző változatának visszaállítása (FFmpegnél az ffprobe-bal együtt)."""
    component = COMPONENTS[key]
    return _restore([directory / f for f in component.files], [_tool_of(f) for f in component.files], notify)


def has_backup(key: str, directory: Path) -> bool:
    return all(backup_path(directory / f).is_file() for f in COMPONENTS[key].files)


def component_backup_version(key: str, directory: Path) -> str:
    return backup_version(directory / COMPONENTS[key].files[0])


# --------------------------------------------------------------------------- #
# A program saját kiadásai
# --------------------------------------------------------------------------- #

def fetch_app_release() -> tuple[str, str] | None:
    """A YTDLP Studio saját legújabb kiadása (verzió, oldal), ha a tároló be van állítva."""
    if not APP_REPO or not re.fullmatch(r"[\w.-]+/[\w.-]+", APP_REPO):
        return None
    raw = _get_json(f"https://api.github.com/repos/{APP_REPO}/releases/latest")
    tag = str(raw.get("tag_name") or "").lstrip("v")
    page = str(raw.get("html_url") or "")
    if not page.startswith(f"https://github.com/{APP_REPO}/"):
        page = f"https://github.com/{APP_REPO}/releases"
    return tag, page
