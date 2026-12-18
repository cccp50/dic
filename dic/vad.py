"""Silero VAD v5 (ONNX, MIT) - speech probability per 32 ms frame.

Two uses:
  * live, while recording in toggle mode: stop after N ms of silence;
  * post-hoc trimming: cut leading/trailing silence before recognition.
"""

from pathlib import Path

import numpy as np

from .log import log

FRAME = 512  # samples at 16 kHz (32 ms)
CONTEXT = 64


def default_model_path() -> Path:
    from . import paths

    return paths.assets_dir() / "silero_vad.onnx"


class VadStream:
    """Streaming wrapper around silero_vad.onnx."""

    def __init__(self, model_path: Path | None = None, threads: int = 0):
        import onnxruntime as ort

        path = Path(model_path) if model_path else default_model_path()
        if not path.exists():
            raise FileNotFoundError(f"silero_vad.onnx не найден: {path}")
        options = ort.SessionOptions()
        options.log_severity_level = 3
        if threads > 0:
            options.intra_op_num_threads = threads
        self._sess = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, CONTEXT), dtype=np.float32)
        self._tail = np.zeros(0, dtype=np.float32)

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, CONTEXT), dtype=np.float32)
        self._tail = np.zeros(0, dtype=np.float32)

    def push(self, chunk: np.ndarray) -> float:
        """Feed arbitrary-length chunk, return speech probability of its last frame."""
        data = np.concatenate([self._tail, np.asarray(chunk, dtype=np.float32).reshape(-1)])
        probs: list[float] = [0.0]
        n = len(data)
        pos = 0
        while n - pos >= FRAME:
            frame = data[pos : pos + FRAME].reshape(1, -1)
            inp = np.concatenate([self._context, frame], axis=1)
            output, state = self._sess.run(
                ["output", "stateN"],
                {"input": inp, "state": self._state, "sr": [16000]},
            )
            self._state = state
            self._context = frame[:, -CONTEXT:].copy()
            probs.append(float(output.reshape(-1)[0]))
            pos += FRAME
        self._tail = data[pos:]
        return probs[-1]

    def trim(self, wav: np.ndarray, threshold: float = 0.45, margin_frames: int = 4) -> np.ndarray:
        """Cut leading/trailing frames whose probability stays below threshold."""
        self.reset()
        n_frames = len(wav) // FRAME
        if n_frames == 0:
            return wav
        probs: list[float] = []
        for i in range(n_frames):
            probs.append(self.push(wav[i * FRAME : (i + 1) * FRAME]))
        voiced = [i for i, p in enumerate(probs) if p > threshold]
        if not voiced:
            return wav
        first = max(0, min(voiced) - margin_frames)
        last = min(n_frames, max(voiced) + margin_frames + 1)
        return wav[first * FRAME : last * FRAME].copy()


def prob_series(wav: np.ndarray, threshold: float = 0.45, silence_ms: int = 1400) -> dict:
    """Offline analysis: does the clip contain speech, and where does it end?

    Returns {"speech": bool, "tail_silence_ms": float}.
    """
    try:
        stream = VadStream()
    except FileNotFoundError as exc:
        log("vad:", exc)
        return {"speech": True, "tail_silence_ms": 0.0}
    stream.reset()
    n_frames = len(wav) // FRAME
    probs = [stream.push(wav[i * FRAME : (i + 1) * FRAME]) for i in range(n_frames)]
    voiced = [i for i, p in enumerate(probs) if p > threshold]
    speech = bool(voiced)
    if speech:
        last = max(voiced)
        tail_silence_ms = (n_frames - 1 - last) * 32.0
    else:
        tail_silence_ms = n_frames * 32.0
    return {"speech": speech, "tail_silence_ms": tail_silence_ms}
