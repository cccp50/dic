"""Portable file layout: everything lives next to the executable."""

import os
import sys
from pathlib import Path


def app_dir() -> Path:
    """Directory of the running application (portable root)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def assets_dir() -> Path:
    """Read-only bundled assets (fonts, sounds, silero VAD)."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            bundled = Path(meipass) / "assets"
            if bundled.is_dir():
                return bundled
    return app_dir() / "assets"


def userdata_dir() -> Path:
    """Writable user data: settings, logs. Created on demand."""
    path = app_dir() / "USERDATA"
    path.mkdir(parents=True, exist_ok=True)
    return path


def models_dir() -> Path:
    """Folder where the user manually puts GigaAM ONNX files."""
    path = app_dir() / "models"
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path() -> Path:
    return userdata_dir() / "settings.json"


def history_dir() -> Path:
    path = userdata_dir() / "HISTORY"
    path.mkdir(parents=True, exist_ok=True)
    return path


def log_path() -> Path:
    return userdata_dir() / "log.txt"


def exe_hint() -> str:
    """Human-readable name of how the app is launched (for autostart)."""
    if getattr(sys, "frozen", False):
        return str(Path(sys.executable))
    return str(app_dir() / "dic.pyw")


def env_note() -> str:
    return os.environ.get("DIC_TEST", "")
