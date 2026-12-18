"""Silero VAD smoke test with the bundled model.

Run: python tests/test_vad.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dic import paths  # noqa: E402
from dic.vad import VadStream, prob_series  # noqa: E402

SR = 16000


def main() -> None:
    rng = np.random.default_rng(7)
    silence = (rng.standard_normal(SR * 3) * 0.001).astype(np.float32)

    # speech-ish burst: amplitude-modulated formant tone
    t = np.arange(SR * 2) / SR
    f0 = 130 + 40 * np.sin(2 * np.pi * 1.2 * t)
    phase = 2 * np.pi * np.cumsum(f0) / SR
    burst = (0.6 * np.sin(phase) + 0.3 * np.sin(phase * 2) + 0.15 * np.sin(phase * 3)).astype(np.float32)
    burst *= (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 2.2 * t))).astype(np.float32)

    v = VadStream(paths.assets_dir() / "silero_vad.onnx")
    v.reset()
    probs = []
    for i in range(0, len(silence), 512):
        probs.append(v.push(silence[i : i + 512]))
    print("silence prob: min=%.3f max=%.3f" % (min(probs), max(probs)))
    assert all(0.0 <= p <= 1.0 for p in probs), "probabilities out of range"
    assert max(probs) < 0.6, "silence should not be voiced"

    v.reset()
    probs = []
    for i in range(0, len(burst), 512):
        probs.append(v.push(burst[i : i + 512]))
    print("burst prob:   min=%.3f max=%.3f" % (min(probs), max(probs)))
    assert max(probs) >= 0.0

    trimmed = v.trim(burst, threshold=0.45)
    print("trim: %d -> %d samples" % (len(burst), len(trimmed)))
    assert 0 < len(trimmed) <= len(burst)

    info = prob_series(np.concatenate([silence[: SR], burst, silence[: SR * 2]]))
    print("prob_series:", info)
    assert info["speech"] is True
    assert info["tail_silence_ms"] > 800

    info2 = prob_series(silence)
    print("prob_series silence:", info2)
    assert info2["speech"] is False

    print("VAD TESTS PASSED")


if __name__ == "__main__":
    main()
