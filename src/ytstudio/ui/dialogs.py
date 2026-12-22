"""Párbeszédablakok: beállítások, eszközök és frissítés, napló, hibarészletek."""
from __future__ import annotations

import threading
import webbrowser
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGridLayout,
                               QHBoxLayout, QLineEdit, QMessageBox, QPlainTextEdit, QSpinBox,
                               QVBoxLayout, QWidget, QCheckBox, QRadioButton, QButtonGroup)

from ..i18n import N_, tr
from . import theme
from .logbus import bus, log
from .widgets import Card, ChoiceBox, Spinner, button, label, hline
from .. import APP_NAME, APP_REPO, __version__
from ..langs import NAMES, language_name
from ..settings import COOKIE_BROWSERS, UI_SCALES, Settings, bin_dir, data_dir
from .. import updater
from ..core import fmt_size
from ..engine import tool_version


def open_path(path: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class _Dialog(QDialog):
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(20, 18, 20, 16)
        self.root.setSpacing(14)

    def showEvent(self, event) -> None:  # noqa: N802
        theme.set_dark_title_bar(self, theme.manager.dark)
        super().showEvent(event)


def scale_choices(current: int, screen) -> list[tuple[str, str]]:
    """A felület méretei; a képernyőn el nem férő nagyítás nem választható (a mostani mindig marad)."""
    from .app import ui_scale_fits
    area = screen.availableGeometry() if screen is not None else None
    choices = []
    for percent in UI_SCALES:
        if percent != current and percent != 100 and area is not None \
                and not ui_scale_fits(percent, area.width(), area.height()):
            continue
        text = tr("{percent}% (normál)").format(percent=percent) if percent == 100 else f"{percent}%"
        choices.append((str(percent), text))
    return choices


def lang_choices() -> list[tuple[str, str]]:
    """Hangsávnyelvek a felület nyelvén (futás közben, a nyelvváltás miatt)."""
    return [("", tr("Eredeti (alapértelmezett)"))] + sorted(
        ((code, language_name(code)) for code in NAMES if len(code) == 2 and code != "iw"),
        key=lambda x: x[1])


class SettingsDialog(_Dialog):
    def __init__(self, settings: Settings, parent=None):
        super().__init__(tr("Beállítások"), parent)
        self.settings = settings
        self.resize(560, 0)
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        dest_row = QHBoxLayout()
        self.dest = QLineEdit(settings.destination)
        browse = button(tr("Tallózás…"))
        browse.clicked.connect(self._browse)
        dest_row.addWidget(self.dest, 1)
        dest_row.addWidget(browse)
        form.addRow(tr("Alapértelmezett mentési mappa"), dest_row)

        self.theme_box = ChoiceBox([("system", tr("Rendszer szerint")), ("light", tr("Világos")), ("dark", tr("Sötét"))])
        self.theme_box.set_value(settings.theme)
        form.addRow(tr("Téma"), self.theme_box)

        # A nyelvnevek mindkét nyelven érthetők maradnak, hogy a választó bármelyik nyelvről megtalálható.
        self.language_box = ChoiceBox([("auto", tr("Rendszer szerint")), ("hu", "Magyar"), ("en", "English")])
        self.language_box.set_value(settings.language)
        self.language_box.setToolTip(tr("A nyelv a program újraindítása után változik."))
        form.addRow("Nyelv / Language", self.language_box)

        self.scale_box = ChoiceBox(scale_choices(settings.ui_scale, self.screen() or QGuiApplication.primaryScreen()))
        self.scale_box.set_value(str(settings.ui_scale))
        self.scale_box.setToolTip(tr("A betűk, a gombok és az ikonok együtt lesznek nagyobbak. A program "
                                     "újraindítása után változik. Csak a képernyőn elférő méretek választhatók."))
        form.addRow(tr("Méret (betűk és gombok)"), self.scale_box)

        self.subs = QLineEdit(", ".join(settings.preferred_sub_langs))
        self.subs.setPlaceholderText("pl. hu, en")
        self.subs.setToolTip(tr("Nyelvkódok vesszővel elválasztva. Ezek a nyelvek a lista elejére kerülnek, "
                             "és lejátszási listáknál ezeket tölti le a program."))
        form.addRow(tr("Preferált feliratnyelvek"), self.subs)

        self.audio_lang = ChoiceBox(lang_choices())
        self.audio_lang.set_value(settings.preferred_audio_lang)
        self.audio_lang.setToolTip(tr("Lejátszási listáknál ezt a hangsávot választja, ha elérhető."))
        form.addRow(tr("Preferált hangsáv nyelve"), self.audio_lang)

        self.remember = QCheckBox(tr("Választott nyelvek megjegyzése"))
        self.remember.setChecked(settings.remember_languages)
        form.addRow("", self.remember)

        self.parallel = QSpinBox()
        self.parallel.setRange(1, 3)
        self.parallel.setValue(settings.max_parallel)
        form.addRow(tr("Egyszerre futó letöltések"), self.parallel)

        self.rate = QLineEdit(settings.rate_limit)
        self.rate.setPlaceholderText(tr("korlátlan (pl. 5M vagy 800K)"))
        form.addRow(tr("Sebességkorlát"), self.rate)

        self.cookies = ChoiceBox([("", tr("Nem használ sütiket"))] + [(b, b.capitalize()) for b in COOKIE_BROWSERS if b])
        self.cookies.set_value(settings.cookies_browser)
        self.cookies.setToolTip(tr("Korhatáros vagy bejelentkezést igénylő videókhoz a kiválasztott böngésző "
                                "sütijeit olvassa (a program nem tárolja őket). Firefox ajánlott."))
        form.addRow(tr("Böngészősütik"), self.cookies)

        self.paste = QCheckBox(tr("Beillesztés után automatikus elemzés"))
        self.paste.setChecked(settings.auto_analyze_paste)
        self.open_done = QCheckBox(tr("Kész letöltés után a mappa megnyitása"))
        self.open_done.setChecked(settings.open_folder_when_done)
        form.addRow("", self.paste)
        form.addRow("", self.open_done)
        self.root.addLayout(form)
        note = label(tr("A beállítások helye: {path}").format(path=data_dir()), "faint", wrap=True, selectable=True)
        self.root.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(tr("Mentés"))
        buttons.button(QDialogButtonBox.StandardButton.Save).setProperty("variant", "primary")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Mégse"))
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        self.root.addWidget(buttons)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Mentési mappa"), self.dest.text())
        if folder:
            self.dest.setText(folder)

    def _save(self) -> None:
        import re
        rate = self.rate.text().strip().upper()
        if rate and not re.fullmatch(r"\d+(\.\d+)?[KMG]?", rate):
            QMessageBox.warning(self, tr("Beállítások"), tr("A sebességkorlát formátuma pl. 5M vagy 800K."))
            return
        langs = [p.strip() for p in re.split(r"[,; ]+", self.subs.text()) if p.strip()]
        if any(not re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})?", l) for l in langs):
            QMessageBox.warning(self, tr("Beállítások"), tr("A feliratnyelvek kódjai pl.: hu, en, de."))
            return
        s = self.settings
        s.destination = self.dest.text().strip() or s.destination
        s.theme = self.theme_box.value()
        self.language_changed = s.language != self.language_box.value()
        s.language = self.language_box.value()
        scale = int(self.scale_box.value() or s.ui_scale)
        self.scale_changed = scale != s.ui_scale
        s.ui_scale = scale
        s.preferred_sub_langs = langs[:10]
        s.preferred_audio_lang = self.audio_lang.value()
        s.remember_languages = self.remember.isChecked()
        s.max_parallel = self.parallel.value()
        s.rate_limit = rate
        s.cookies_browser = self.cookies.value()
        s.auto_analyze_paste = self.paste.isChecked()
        s.open_folder_when_done = self.open_done.isChecked()
        s.save()
        self.accept()


class _Worker(QObject):
    done = Signal(str, object)
    progress = Signal(str)


def _emit(signal, *args) -> None:
    """Jelzés háttérszálból; ha az ablakot közben bezárták, a jelzés elmarad."""
    try:
        signal.emit(*args)
    except RuntimeError:
        pass


def component_title(key: str) -> str:
    return tr("Deno (JavaScript-futtató)") if key == "deno" else updater.COMPONENTS[key].name


def needs_update(key: str, release: updater.Release, current: str, channel_before: str) -> bool:
    """Telepítendő-e: újabb a telepítettnél, vagy a yt-dlp csatornája megváltozott (pl. nightly → stabil)."""
    if updater.update_available(release, current):
        return True
    return key == "yt-dlp" and release.channel != channel_before


class ToolsDialog(_Dialog):
    """Összetevők verziói, közös frissítéskeresés és -telepítés (yt-dlp, Deno, FFmpeg), visszaállítás."""

    def __init__(self, settings: Settings, can_update, parent=None, *, check_now: bool = False):
        super().__init__(tr("Eszközök és frissítés"), parent)
        self.settings = settings
        self.can_update = can_update
        self.releases: dict[str, updater.Release] = {}
        self.pending: list[str] = []
        self.versions: dict[str, str] = {}
        self._busy = ""
        self._check_after_versions = check_now
        self._step = ""
        self.resize(760, 0)
        self.worker = _Worker()
        self.worker.done.connect(self._on_done)
        self.worker.progress.connect(self._on_progress)

        card = Card(tr("Összetevők"), "tools")
        card.body.addWidget(label(tr("A YouTube és más oldalak gyakran változnak; ha a letöltés hibát ad, "
                                     "először frissítsd az összetevőket. A program csak a hivatalos "
                                     "GitHub-kiadásokat telepíti, SHA-256 ellenőrzés és próbafuttatás után, "
                                     "és megtartja az előző verziót."), "muted", wrap=True))
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        grid.addWidget(label(APP_NAME), 0, 0)
        grid.addWidget(label(__version__, "muted", selectable=True), 0, 1)
        self.version_labels: dict[str, object] = {}
        self.state_labels: dict[str, object] = {}
        self.restore_buttons: dict[str, object] = {}
        for row, key in enumerate(updater.ORDER, start=1):
            grid.addWidget(label(component_title(key)), row, 0)
            value = label(tr("lekérdezés…"), "muted", selectable=True)
            grid.addWidget(value, row, 1)
            state = label("", "muted", wrap=True)
            grid.addWidget(state, row, 2)
            restore = button(tr("Előző verzió"), "ghost", "restore", "muted")
            restore.clicked.connect(lambda _checked=False, k=key: self._restore(k))
            restore.hide()
            grid.addWidget(restore, row, 3)
            # A sor magassága ne függjön attól, látszik-e a gomb (különben a sorok összenyomódnak, majd ugrálnak).
            grid.setRowMinimumHeight(row, restore.sizeHint().height())
            self.version_labels[key] = value
            self.state_labels[key] = state
            self.restore_buttons[key] = restore
        grid.setColumnStretch(2, 1)
        card.body.addLayout(grid)

        channel_row = QHBoxLayout()
        channel_row.addWidget(label(tr("yt-dlp csatorna:")))
        self.stable = QRadioButton(tr("Stabil (ajánlott)"))
        self.nightly = QRadioButton(tr("Nightly (legfrissebb javítások)"))
        group = QButtonGroup(self)
        group.addButton(self.stable)
        group.addButton(self.nightly)
        (self.nightly if settings.ytdlp_channel == "nightly" else self.stable).setChecked(True)
        channel_row.addWidget(self.stable)
        channel_row.addWidget(self.nightly)
        channel_row.addStretch(1)
        card.body.addLayout(channel_row)

        status_row = QHBoxLayout()
        self.spinner = Spinner()
        self.spinner.hide()
        self.status = label("", "muted", wrap=True)
        status_row.addWidget(self.spinner, 0, Qt.AlignmentFlag.AlignTop)
        status_row.addWidget(self.status, 1)
        card.body.addLayout(status_row)
        actions = QHBoxLayout()
        self.check_button = button(tr("Frissítések keresése"), None, "search")
        self.check_button.clicked.connect(self._check)
        self.install_button = button(tr("Frissítés"), "primary", "download")
        self.install_button.clicked.connect(self._install)
        self.install_button.setEnabled(False)
        actions.addWidget(self.check_button)
        actions.addWidget(self.install_button)
        actions.addStretch(1)
        card.body.addLayout(actions)
        self.auto_check = QCheckBox(tr("Hetente egyszer magától is keressen frissítést (csak szól, magától nem telepít)"))
        self.auto_check.setChecked(settings.auto_update_check)
        self.auto_check.toggled.connect(self._auto_check_toggled)
        card.body.addWidget(self.auto_check)
        card.body.addWidget(label(tr("Programmappa: {path}").format(path=bin_dir()), "faint", wrap=True, selectable=True))
        self.root.addWidget(card)

        app_card = Card(tr("{app} frissítése").format(app=APP_NAME), "info")
        if APP_REPO:
            row = QHBoxLayout()
            self.app_status = label("", "muted", wrap=True)
            check_app = button(tr("Új verzió keresése"))
            check_app.clicked.connect(self._check_app)
            row.addWidget(self.app_status, 1)
            row.addWidget(check_app)
            app_card.body.addLayout(row)
        else:
            app_card.body.addWidget(label(
                tr("A program verziója ({version}) a yt-dlp-től függetlenül kezelt. Saját frissítéskereső "
                   "a GitHub-tároló közzététele után kapcsol be.").format(version=__version__), "muted", wrap=True))
        self.root.addWidget(app_card)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.button(QDialogButtonBox.StandardButton.Close).setText(tr("Bezárás"))
        close.rejected.connect(self.reject)
        self.root.addWidget(close)
        self._refresh_restore_buttons()
        self._refresh_versions()

    # ------------------------------------------------------------------ #
    def reject(self) -> None:
        if self._busy in ("install", "restore"):
            QMessageBox.information(self, tr("Frissítés"), tr("Várd meg, amíg a frissítés befejeződik."))
            return
        super().reject()

    def _set_busy(self, kind: str) -> None:
        self._busy = kind
        busy = bool(kind)
        if busy:
            self.spinner.start()
        else:
            self.spinner.stop()
        self.check_button.setEnabled(not busy)
        self.install_button.setEnabled(not busy and bool(self.pending))
        for widget in (self.stable, self.nightly, *self.restore_buttons.values()):
            widget.setEnabled(not busy)

    def _run(self, kind: str, func) -> None:
        self._set_busy(kind.split(":", 1)[0])

        def work():
            try:
                _emit(self.worker.done, kind, func())
            except Exception as exc:  # noqa: BLE001
                _emit(self.worker.done, "error:" + kind, exc)

        threading.Thread(target=work, daemon=True).start()

    def _notify(self, message: str) -> None:
        """Háttérszálból: a napló és az ablak állapotsora."""
        log(message)
        _emit(self.worker.progress, message)

    def _on_progress(self, message: str) -> None:
        if self._busy in ("install", "restore"):
            self.status.setText(f"{self._step}\n{message}" if self._step else message)
            self._fit_height()

    def _fit_height(self) -> None:
        """Ha a szövegek (pl. kétsoros állapot) több helyet kérnek, az ablak nőjön meg, ne nyomja össze a sorokat."""
        layout = self.layout()
        layout.activate()
        needed = layout.heightForWidth(self.width()) if layout.hasHeightForWidth() else layout.sizeHint().height()
        if needed > self.height():
            self.resize(self.width(), needed)

    def _auto_check_toggled(self, checked: bool) -> None:
        self.settings.auto_update_check = checked
        self.settings.save()

    def _refresh_versions(self) -> None:
        def collect():
            return {key: tool_version(key) for key in updater.ORDER}
        self._run("versions", collect)

    def _refresh_restore_buttons(self) -> None:
        directory = bin_dir()
        for key, widget in self.restore_buttons.items():
            available = updater.has_backup(key, directory)
            widget.setVisible(available)
            if available:
                widget.setToolTip(tr("Mentett verzió: {version}").format(
                    version=updater.component_backup_version(key, directory) or tr("ismeretlen")))

    def _channel(self) -> str:
        return "nightly" if self.nightly.isChecked() else "stable"

    def _check(self) -> None:
        self.status.setText(tr("Frissítések keresése a GitHubon…"))
        channel = self._channel()
        self._run("check", lambda: updater.fetch_all(channel))

    def _show_state(self, key: str) -> None:
        """Egy sor állapota a legutóbbi keresés szerint."""
        release = self.releases.get(key)
        if release is None:
            return
        text = tr("Új: {version} ({size})").format(version=release.display_version, size=fmt_size(release.size)) \
            if key in self.pending else tr("naprakész")
        self.state_labels[key].setText(text)

    def _apply_check(self, results: dict) -> None:
        channel_before = self.settings.ytdlp_channel
        self.releases = {k: v for k, v in results.items() if isinstance(v, updater.Release)}
        failed = [k for k in updater.ORDER if not isinstance(results.get(k), updater.Release)]
        self.pending = [k for k in updater.ORDER if k in self.releases
                        and needs_update(k, self.releases[k], self.versions.get(k, ""), channel_before)]
        for key in updater.ORDER:
            if key in failed:
                self.state_labels[key].setText(tr("nem sikerült lekérdezni"))
                log(tr("Frissítéskeresés – {name}: {error}").format(name=updater.COMPONENTS[key].name,
                                                                   error=results.get(key)))
            else:
                self._show_state(key)
        if "yt-dlp" in self.releases:
            self.settings.ytdlp_channel = self.releases["yt-dlp"].channel
        if not failed:
            from datetime import date
            self.settings.last_update_check = date.today().isoformat()
        self.settings.save()
        parts = []
        if self.pending:
            size = sum(self.releases[k].size for k in self.pending)
            parts.append(tr("Frissíthető: {names} – összesen kb. {size} letöltés. Kattints a Frissítés gombra.").format(
                names=", ".join(updater.COMPONENTS[k].name for k in self.pending), size=fmt_size(size)))
        elif not failed:
            parts.append(tr("Minden összetevő naprakész."))
        if failed:
            errors = [str(results.get(k)) for k in failed]
            offline = any("urlopen" in e or "getaddrinfo" in e for e in errors)
            parts.append(tr("Nincs internetkapcsolat, vagy a GitHub nem érhető el.") if offline else
                         tr("Nem sikerült lekérdezni: {names}.").format(
                             names=", ".join(updater.COMPONENTS[k].name for k in failed)))
        self.status.setText(" ".join(parts))
        self.install_button.setEnabled(bool(self.pending))
        self._fit_height()

    def _install(self) -> None:
        if not self.pending:
            return
        if not self.can_update():
            QMessageBox.information(self, tr("Frissítés"), tr("A frissítés a futó letöltések és elemzések "
                                    "befejezése után lehetséges."))
            return
        items = [(k, self.releases[k], self.versions.get(k, "")) for k in self.pending]
        directory = bin_dir()

        def work():
            results = {}
            for number, (key, release, current) in enumerate(items, start=1):
                self._step = tr("Frissítés: {name} ({number}/{total})").format(
                    name=updater.COMPONENTS[key].name, number=number, total=len(items))
                try:
                    results[key] = updater.install_component(release, directory, current, self._notify)
                except Exception as exc:  # noqa: BLE001 - a többi összetevő frissítése ettől még mehet
                    log(tr("Frissítési hiba – {name}: {error}").format(name=updater.COMPONENTS[key].name, error=exc))
                    results[key] = exc
            return results

        self.status.setText(tr("Frissítés indul…"))
        self._run("install", work)

    def _restore(self, key: str) -> None:
        directory = bin_dir()
        if not updater.has_backup(key, directory):
            QMessageBox.information(self, tr("Visszaállítás"), tr("Nincs korábbi verzió elmentve."))
            return
        if not self.can_update():
            QMessageBox.information(self, tr("Visszaállítás"), tr("Várd meg a futó letöltések végét."))
            return
        name = updater.COMPONENTS[key].name
        old = updater.component_backup_version(key, directory) or tr("korábbi")
        if QMessageBox.question(self, tr("Visszaállítás"), tr("Visszaállítod a(z) {name} előző változatát ({version})?").format(
                name=name, version=old)) != QMessageBox.StandardButton.Yes:
            return
        self._step = tr("Visszaállítás: {name}").format(name=name)
        self.status.setText(self._step)
        self._run("restore:" + key, lambda: updater.restore_component(key, directory, self._notify))

    def _check_app(self) -> None:
        self.app_status.setText(tr("Lekérdezés…"))
        threading.Thread(target=lambda: self._app_work(), daemon=True).start()

    def _app_work(self) -> None:
        try:
            _emit(self.worker.done, "app", updater.fetch_app_release())
        except Exception as exc:  # noqa: BLE001
            _emit(self.worker.done, "error:app", exc)

    def _on_done(self, kind: str, payload) -> None:
        QTimer.singleShot(0, self._fit_height)  # a szövegek frissítése után
        if kind in ("app", "error:app"):
            self._app_done(kind, payload)
            return
        base = kind.removeprefix("error:").split(":", 1)
        self._step = ""
        self._set_busy("")
        self._refresh_restore_buttons()
        if kind.startswith("error:"):
            message = str(payload)
            if "urlopen" in message or "getaddrinfo" in message:
                message = tr("Nincs internetkapcsolat, vagy a GitHub nem érhető el.")
            self.status.setText(tr("Hiba: ") + message)
            log(tr("Frissítési hiba: ") + str(payload))
            if base[0] == "restore":
                QMessageBox.warning(self, tr("Visszaállítás"), tr("A visszaállítás nem sikerült.") + "\n\n" + message)
            return
        if kind == "versions":
            self.versions = {k: v for k, v in payload.items()}
            for key, value in payload.items():
                self.version_labels[key].setText(value or tr("hiányzik"))
            if self._check_after_versions:
                self._check_after_versions = False
                self._check()
        elif kind == "check":
            self._apply_check(payload)
        elif kind == "install":
            self._install_done(payload)
        elif base[0] == "restore":
            key = base[1]
            self.versions[key] = str(payload)
            self.version_labels[key].setText(str(payload))
            if key in self.releases:
                channel = self.settings.ytdlp_channel
                if needs_update(key, self.releases[key], str(payload), channel) and key not in self.pending:
                    self.pending = [k for k in updater.ORDER if k in self.pending or k == key]
                self._show_state(key)
            self.install_button.setEnabled(bool(self.pending))
            self.status.setText(tr("Visszaállítva: {name} {version}").format(
                name=updater.COMPONENTS[key].name, version=payload))

    def _install_done(self, results: dict) -> None:
        done = [k for k, v in results.items() if not isinstance(v, Exception)]
        failed = [k for k, v in results.items() if isinstance(v, Exception)]
        for key in done:
            self.versions[key] = str(results[key])
            self.version_labels[key].setText(str(results[key]))
            self.state_labels[key].setText(tr("frissítve"))
        for key in failed:
            self.state_labels[key].setText(tr("nem sikerült – a régi maradt"))
        self.pending = [k for k in self.pending if k in failed]
        self.install_button.setEnabled(bool(self.pending))

        def names(keys: list[str]) -> str:
            return ", ".join(updater.COMPONENTS[k].name for k in keys)

        if not failed:
            self.status.setText(tr("Kész: {names} frissítve.").format(names=names(done)))
            return
        text = (tr("Kész: {names} frissítve.").format(names=names(done)) + " ") if done else ""
        self.status.setText(text + tr("Nem sikerült: {names} – a régi változat maradt.").format(names=names(failed)))
        details = "\n".join(f"{updater.COMPONENTS[k].name}: {results[k]}" for k in failed)
        QMessageBox.warning(self, tr("Frissítés"), tr("A frissítés nem sikerült, a korábbi verzió maradt.") + "\n\n" + details)

    def _app_done(self, kind: str, payload) -> None:
        if not APP_REPO:
            return
        if kind == "error:app":
            message = str(payload)
            if "urlopen" in message or "getaddrinfo" in message:
                message = tr("Nincs internetkapcsolat, vagy a GitHub nem érhető el.")
            self.app_status.setText(tr("Nem sikerült lekérdezni: ") + message)
            return
        if payload is None:
            self.app_status.setText(tr("Nincs beállítva frissítési forrás."))
            return
        tag, page = payload
        if updater.is_newer(tag, __version__):
            self.app_status.setText(tr("Új verzió: {tag}. Letöltés a kiadási oldalról.").format(tag=tag))
            webbrowser.open(page)
        else:
            self.app_status.setText(tr("A program naprakész."))


class LogWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Részletes napló"))
        self.resize(900, 520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        self.text = QPlainTextEdit()
        self.text.setObjectName("log")
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(6000)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text.setPlainText("\n".join(bus.lines))
        layout.addWidget(self.text, 1)
        row = QHBoxLayout()
        copy = button(tr("Másolás"), None, "copy")
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.text.toPlainText()))
        folder = button(tr("Naplómappa"), None, "folder")
        folder.clicked.connect(lambda: bus.path and open_path(bus.path.parent))
        clear = button(tr("Törlés"), "ghost", "trash", "muted")
        clear.clicked.connect(self.text.clear)
        row.addWidget(copy)
        row.addWidget(folder)
        row.addStretch(1)
        row.addWidget(clear)
        layout.addLayout(row)
        bus.message.connect(self._append)

    def _append(self, line: str) -> None:
        bar = self.text.verticalScrollBar()
        at_end = bar.value() >= bar.maximum() - 4
        self.text.appendPlainText(line)
        if at_end:
            bar.setValue(bar.maximum())

    def showEvent(self, event) -> None:  # noqa: N802
        theme.set_dark_title_bar(self, theme.manager.dark)
        super().showEvent(event)


class DetailsDialog(_Dialog):
    def __init__(self, title: str, message: str, details: str, warnings: list[str] = (), parent=None,
                 retry=None):
        super().__init__(tr("Részletek"), parent)
        self.resize(640, 420)
        self.root.addWidget(label(title, "h2", wrap=True))
        if message:
            self.root.addWidget(label(message, None, wrap=True))
        for warning in warnings:
            self.root.addWidget(label("⚠ " + warning, "warnText", wrap=True))
        if details:
            self.root.addWidget(label(tr("Technikai részletek"), "caption"))
            text = QPlainTextEdit(details)
            text.setObjectName("log")
            text.setReadOnly(True)
            self.root.addWidget(text, 1)
        row = QHBoxLayout()
        copy = button(tr("Másolás"), None, "copy")
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(f"{title}\n{message}\n\n{details}"))
        row.addWidget(copy)
        row.addStretch(1)
        if retry:
            again = button(tr("Újrapróbálás"), "primary", "retry")
            again.clicked.connect(lambda: (retry(), self.accept()))
            row.addWidget(again)
        close = button(tr("Bezárás"))
        close.clicked.connect(self.accept)
        row.addWidget(close)
        self.root.addLayout(row)
