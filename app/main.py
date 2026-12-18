"""Genki Study — offline desktop companion (PySide6).

Run with run.bat or:  python app\\main.py
"""
import json
import os
import sys
import traceback


# Make "app" importable for source runs (python app\main.py) before anything else.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import paths  # noqa: E402  (no Qt imports: safe before the runtime check)

APP_DIR = paths.app_dir()
ICON_PATH = os.path.join(APP_DIR, "assets", "genki.ico")


def _log(msg):
    """Best-effort early log line (works before Qt/PySide6 is imported)."""
    paths.log("BOOT", msg)


# Never let inherited Qt environment variables override the bundled plugins.
for _qt_var in ("QT_QPA_PLATFORM", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"):
    os.environ.pop(_qt_var, None)


def _check_runtime():
    """Before Qt loads, verify the bundled runtime is complete so a mid-update
    launch shows a friendly message instead of the cryptic Qt plugin error."""
    if not getattr(sys, "frozen", False):
        return True
    missing = paths.missing_runtime_files(APP_DIR)
    if missing:
        _log("incomplete install detected; missing: " + "; ".join(missing))
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                "Genki Study's files are incomplete — an update may still be running. "
                "Wait a moment and try again. Nothing was damaged.",
                "Genki Study", 0x30)  # MB_ICONWARNING
        except Exception:
            pass
        return False
    return True


_log("starting")
if not _check_runtime():
    sys.exit(1)

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from app import models as M
from app.data_store import DataStore
from app.engine import Progress
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme, set_titlebar_dark


def _log_error(exc_type, exc_value, exc_tb):
    """Append any unhandled exception to data\\state\\app.log (plus console)."""
    try:
        msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        print(msg, file=sys.stderr)
        paths.log("UNHANDLED EXCEPTION", "\n" + msg)
    except Exception:
        pass


sys.excepthook = _log_error


def load_data():
    with open(paths.data_path("genki-data.json"), encoding="utf-8") as f:
        return json.load(f)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Genki Study")
    app.setStyle("Fusion")
    if os.path.exists(ICON_PATH):
        app.setWindowIcon(QIcon(ICON_PATH))

    data = load_data()
    store = DataStore(os.path.join(paths.state_dir(), "progress.json"))
    progress = Progress(store)
    dark = bool(progress.data.get("darkMode"))

    window = MainWindow(data, progress)
    window.resize(1500, 950)
    if os.path.exists(ICON_PATH):
        window.setWindowIcon(QIcon(ICON_PATH))
    apply_theme(dark)
    set_titlebar_dark(window, dark)
    _log(f"window ready v{M.VERSION}")
    window.show()
    if store.recovered_from:
        _log(f"progress.json unreadable; recovered from {store.recovered_from}")
        QMessageBox.warning(
            window, "Progress restored",
            "Your progress file could not be read, so Genki Study loaded your most recent "
            "backup instead. The unreadable file was kept in data\\state as "
            "progress.corrupt-<date>.json.")
    elif store.corrupt_copy:
        _log(f"progress.json unreadable and no usable backup; kept {store.corrupt_copy}")
        QMessageBox.warning(
            window, "Progress could not be read",
            "Your progress file could not be read and no backup was usable, so Genki Study "
            f"started fresh. The unreadable file was kept at:\n{store.corrupt_copy}")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
