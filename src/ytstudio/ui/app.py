"""Az alkalmazás indítása: DPI, betűtípus, téma, hibakezelés."""
from __future__ import annotations

import os
import sys
import traceback

from PySide6.QtCore import QLibraryInfo, QLocale, Qt, QTranslator
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from ..i18n import tr
from .. import APP_ID, APP_NAME, __version__, i18n
from ..settings import UI_SCALES, Settings
from . import theme
from .logbus import log

# A főablak legkisebb kényelmesen használható mérete logikai pontban (a képernyő szabad területe, a címsorral
# együtt; a tartalom görgethető). Ennél kisebb helyre vezető nagyítást a Beállítások nem kínál fel.
MIN_USABLE_WIDTH = 720
MIN_USABLE_HEIGHT = 500


_applied_scale: int | None = None


def apply_ui_scale(percent: int) -> float:
    """A teljes felület nagyítása (betűk, gombok, ikonok együtt); a QApplication létrehozása előtt kell hívni.

    A Qt a ``QT_SCALE_FACTOR`` értékét a Windows saját nagyítására szorozza rá; a ``create_app`` a
    QApplication létrehozása után törli, hogy a programból indított folyamatok (pl. a kész videót megnyitó
    lejátszó) ne örököljék.
    """
    global _applied_scale
    _applied_scale = percent if percent in UI_SCALES else 100
    os.environ["QT_SCALE_FACTOR"] = f"{_applied_scale / 100:g}"
    return _applied_scale / 100


def current_ui_scale() -> int:
    """A futó folyamat nagyítása százalékban."""
    if _applied_scale is not None:
        return _applied_scale
    try:
        return round(float(os.environ.get("QT_SCALE_FACTOR") or 1) * 100)
    except ValueError:
        return 100


def ui_scale_fits(percent: int, available_width: int, available_height: int, current: int | None = None) -> bool:
    """Elfér-e a főablak a képernyőn ``percent`` nagyítással (a méretek a mostani nagyítás logikai pontjai)."""
    ratio = (current or current_ui_scale()) / percent
    return available_width * ratio >= MIN_USABLE_WIDTH and available_height * ratio >= MIN_USABLE_HEIGHT


def _excepthook(exc_type, exc, tb) -> None:
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    log(tr("VÁRATLAN HIBA:") + "\n" + text)
    app = QApplication.instance()
    if app is not None:
        QMessageBox.critical(None, APP_NAME, tr("Váratlan hiba történt. A program tovább használható, "
                                                "a részleteket a Napló ablakban és a data/logs mappában "
                                                "találod.") + f"\n\n{exc_type.__name__}: {exc}")


def create_app(argv: list[str] | None = None) -> QApplication:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{APP_ID}.App")
        except (OSError, AttributeError):
            pass
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    if _applied_scale is not None:
        # A Qt induláskor beolvasta; a gyerekfolyamatok (lejátszó, Intéző, újraindítás) ne örököljék.
        os.environ.pop("QT_SCALE_FACTOR", None)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(APP_ID)
    app.setStyle("Fusion")
    font = QFont("Segoe UI Variable Text")
    if not font.exactMatch():
        font = QFont("Segoe UI")
    font.setPointSizeF(10)
    app.setFont(font)
    return app


def selftest(output: str) -> int:
    """Indítási önellenőrzés (pl. tiszta Windows-környezetben): ablak + összetevők."""
    import json
    import platform
    from pathlib import Path
    from PySide6.QtCore import QTimer
    from .. import engine
    from ..settings import app_dir, data_dir
    result: dict = {"version": __version__, "python": platform.python_version(),
                    "frozen": bool(getattr(sys, "frozen", False)), "app_dir": str(app_dir())}
    code = 1
    try:
        settings = Settings.load()
        result["ui_scale"] = round(apply_ui_scale(settings.ui_scale) * 100)
        app = create_app([sys.argv[0]])
        result["language"] = apply_language(app, settings.language)
        theme.manager.apply(settings.theme)
        from .main_window import MainWindow
        window = MainWindow(settings)
        window.show()
        QTimer.singleShot(1500, app.quit)
        app.exec()
        result["window"] = {"shown": True, "width": window.width(), "height": window.height(),
                            "dpr": window.devicePixelRatioF()}
        available = window.screen().availableGeometry()
        result["window"]["screen"] = [available.width(), available.height()]
        result["window"]["fits"] = (window.frameGeometry().width() <= available.width()
                                    and window.frameGeometry().height() <= available.height())
        result["child_env_clean"] = "QT_SCALE_FACTOR" not in os.environ
        result["tools"] = {name: engine.tool_version(name) for name in ("yt-dlp", "ffmpeg", "ffprobe", "deno")}
        try:
            from PySide6 import QtMultimedia  # noqa: F401
            result["multimedia"] = True
        except Exception as exc:  # noqa: BLE001
            result["multimedia"] = f"hiba: {exc}"
        result["data_dir"] = str(data_dir())
        result["ok"] = all(result["tools"].values())
        code = 0 if result["ok"] else 2
        window.close()
    except Exception:  # noqa: BLE001
        result["error"] = traceback.format_exc()
    Path(output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return code


def apply_language(app: QApplication, setting: str) -> str:
    """A felület nyelvének beállítása; magyarnál a Qt saját feliratai (Igen/Nem…) is magyarok."""
    language = i18n.set_language(setting)
    if language == "hu":
        translator = QTranslator(app)
        if translator.load(QLocale(QLocale.Language.Hungarian), "qtbase", "_",
                           QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(translator)
    return language


def restart() -> None:
    """Az alkalmazás újraindítása (pl. nyelvváltás után)."""
    from PySide6.QtCore import QProcess
    arguments = sys.argv[1:] if getattr(sys, "frozen", False) else sys.argv
    QProcess.startDetached(sys.executable, arguments)


def run() -> int:
    if "--selftest" in sys.argv:
        index = sys.argv.index("--selftest")
        target = sys.argv[index + 1] if len(sys.argv) > index + 1 else "selftest.json"
        return selftest(target)
    settings = Settings.load()
    apply_ui_scale(settings.ui_scale)
    app = create_app()
    sys.excepthook = _excepthook
    apply_language(app, settings.language)
    theme.manager.apply(settings.theme)
    try:
        hints = QGuiApplication.styleHints()
        hints.colorSchemeChanged.connect(lambda _s: theme.manager.mode == "system" and theme.manager.apply())
    except AttributeError:
        pass
    from .main_window import MainWindow
    window = MainWindow(settings)
    log(f"{APP_NAME} {__version__} elindult.")
    window.restore_queue()
    window.show()
    theme.set_dark_title_bar(window, theme.manager.dark)
    window.schedule_update_check()
    return app.exec()
