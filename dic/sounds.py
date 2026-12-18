"""Short feedback sounds, played through winsound (no audio stack needed).

WAV files are generated once by tools/make_sounds.py and shipped in
assets/sounds/. Nothing is synthesised at runtime.
"""

from pathlib import Path

from . import paths

_FILES = {
    "start": "rec_start.wav",
    "stop": "rec_stop.wav",
    "done": "done.wav",
    "error": "error.wav",
}


def sound_path(name: str) -> Path:
    return paths.assets_dir() / "sounds" / _FILES[name]


def play(name: str) -> None:
    try:
        import winsound

        path = sound_path(name)
        if path.exists():
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        pass  # sounds are cosmetic; silence is fine
