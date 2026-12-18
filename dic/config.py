"""Settings: one portable JSON file in USERDATA, human-editable."""

import json
import threading
from pathlib import Path
from typing import Any

from . import paths
from .log import log

_lock = threading.RLock()

DEFAULTS: dict[str, Any] = {
    "version": 1,
    "theme": "dark",                 # "dark" | "light"
    # --- dictation ---
    "ptt_key": "rctrl",                # hold-to-talk key, see hotkeys.KEY_CHOICES
    "min_record_ms": 350,            # shorter utterances are ignored
    "max_record_s": 120,             # hard cap
    "vad_trim": True,                # cut leading/trailing silence before ASR
    # --- insertion ---
    "insert_method": "type",         # "type" (по символам) | "paste" (Ctrl+V)
    "restore_clipboard": True,
    "restore_delay_ms": 700,         # when to put the old clipboard content back
    "paste_delay_ms": 120,           # pause between clipboard set and Ctrl+V
    # --- text polish ---
    "capitalize": False,             # capitalise the first letter
    "final_period": False,           # append a period at the end
    # --- microphone ---
    "mic_device": -1,                # -1 = system default
    # --- model ---
    "model_choice": "auto",          # "auto" | "rnnt" | "ctc"
    "asr_threads": 0,                # 0 = auto
    # --- look and feel ---
    "overlay": False,
    "sounds": False,
}


def _deep_merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    for key, value in extra.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def load() -> dict[str, Any]:
    """Load settings, fill missing keys with defaults (never raises)."""
    with _lock:
        data = json.loads(json.dumps(DEFAULTS))  # deep copy
        path: Path = paths.settings_path()
        if path.exists():
            try:
                stored = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(stored, dict):
                    _deep_merge(data, stored)
            except (OSError, json.JSONDecodeError) as exc:
                log("config:", "не удалось прочитать, использую умолчания:", exc)
        return data


def save(data: dict[str, Any]) -> None:
    """Write settings atomically (tmp file, then rename)."""
    with _lock:
        path: Path = paths.settings_path()
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
    log("config:", "сохранено")


def get(key: str) -> Any:
    return load().get(key, DEFAULTS.get(key))
