"""One place that knows where the app's files live, plus the shared log writer.

Works for source runs, PyInstaller onedir (exe next to data\\) and onefile.
Must stay importable before Qt loads (no PySide6 imports here).
"""
import glob
import os
import sys
from datetime import datetime


def app_dir():
    """Folder holding data\\ and assets\\."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
        if os.path.exists(os.path.join(base, "data")):
            return base                       # installed / onedir: exe sits in the app root
        parent = os.path.dirname(base)
        if os.path.exists(os.path.join(parent, "data")):
            return parent                     # dist\<name>\ layout
        return base
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def data_path(*parts):
    return os.path.join(app_dir(), "data", *parts)


def state_dir():
    return data_path("state")


def log_path():
    return os.path.join(state_dir(), "app.log")


def log(tag, msg):
    """Append one line to data\\state\\app.log. Never raises."""
    try:
        path = log_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat()}] {tag} {msg}\n")
    except Exception:
        pass


def missing_runtime_files(root):
    """Critical bundled files absent under root\\_internal (empty list = complete).

    The Python DLL is matched by pattern so a rebuild on a newer Python
    (python311.dll, python315.dll, ...) still passes."""
    internal = os.path.join(root, "_internal")
    critical = [
        os.path.join("PySide6", "Qt6Core.dll"),
        os.path.join("PySide6", "Qt6Gui.dll"),
        os.path.join("PySide6", "Qt6Widgets.dll"),
        os.path.join("PySide6", "plugins", "platforms", "qwindows.dll"),
    ]
    missing = [rel for rel in critical if not os.path.exists(os.path.join(internal, rel))]
    if not [p for p in glob.glob(os.path.join(internal, "python3*.dll"))
            if os.path.basename(p).lower() != "python3.dll"]:
        missing.append("python3XX.dll")
    return missing
