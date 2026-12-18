"""Генерация четырёх звуков обратной связи (assets/sounds/) — один раз.

Глухие, премиальные, как у лучших приложений macOS: низкий мягкий тон,
плавная атака, протянное затухание, без резких верхов. Запуск:

    python tools/make_sounds.py
"""
import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "assets" / "sounds"
SR = 48000


def _soft(wav: np.ndarray, smooth: int = 6) -> np.ndarray:
    """Лёгкое сглаживание: убирает цифровой верх, добавляет тепла."""
    if smooth <= 1:
        return wav
    kernel = np.ones(smooth) / smooth
    return np.convolve(wav, kernel, mode="same")


def note(freq: float, dur: float, vol: float, attack: float = 0.008, decay: float = 7.0) -> np.ndarray:
    """Один мягкий тон: атака-косинус, затухание по экспоненте."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * freq * t)
    body = 0.35 * np.sin(2 * np.pi * freq * 0.5 * t)  # подголосок октавой ниже
    env = (1.0 - np.exp(-t / attack)) * np.exp(-t / (dur / decay))
    env = env / max(1e-9, env.max())
    return (tone + body) * env * vol


def tone(path: Path, notes: list[tuple[float, float, float, float]], dur: float, vol: float) -> None:
    """Складывает несколько нот с разным началом в один звук."""
    n = int(SR * dur)
    wav = np.zeros(n)
    for freq, start, length, level in notes:
        piece = note(freq, length, level)
        a = int(SR * start)
        b = min(n, a + len(piece))
        wav[a:b] += piece[: b - a]
    wav = _soft(wav)
    peak = float(np.max(np.abs(wav))) or 1.0
    wav = wav / peak * vol
    with wave.open(str(path), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(SR)
        fh.writeframes((wav * 32767).astype(np.int16).tobytes())
    print("wrote", path.name)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    # начало записи: низкий мягкий «тук»
    tone(OUT / "rec_start.wav", [(196.0, 0.0, 0.10, 0.9), (233.0, 0.045, 0.09, 0.5)], 0.16, 0.30)
    # конец записи: такой же, чуть ниже и тише
    tone(OUT / "rec_stop.wav", [(165.0, 0.0, 0.13, 0.9), (196.0, 0.05, 0.11, 0.45)], 0.19, 0.26)
    # готово: два мягких колокола, как удары маримбы
    tone(OUT / "done.wav", [(392.0, 0.0, 0.30, 0.8), (587.3, 0.075, 0.34, 0.55)], 0.44, 0.24)
    # ошибка: глухой низкий двойной сигнал
    tone(OUT / "error.wav", [(131.0, 0.0, 0.11, 0.9), (131.0, 0.13, 0.13, 0.9)], 0.28, 0.28)


if __name__ == "__main__":
    main()