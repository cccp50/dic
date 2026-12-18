"""Tiny append-only log. Kept small on purpose; no network, no fanciness."""

import datetime
import threading
from pathlib import Path

from .paths import log_path

_MAX_BYTES = 512 * 1024
_lock = threading.Lock()


def log(*parts: object) -> None:
    line = "[{}] {}".format(
        datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        " ".join(str(p) for p in parts),
    )
    try:
        with _lock:
            path: Path = log_path()
            if path.exists() and path.stat().st_size > _MAX_BYTES:
                path.write_text("", encoding="utf-8")
            with path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
    except OSError:
        pass
