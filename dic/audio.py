"""Microphone capture with sounddevice (PortAudio). 16 kHz mono float32."""

import threading
import time
from collections import deque

import numpy as np

from .log import log


class MicError(RuntimeError):
    pass


class MicRecorder:
    """Records until stop() is called; level metering included."""

    SAMPLE_RATE = 16000
    BLOCK = 480  # 30 ms

    def __init__(self, device: int = -1):
        self.device = device
        self._stream = None
        self._blocks: deque[np.ndarray] = deque()
        self._vad_blocks: deque[np.ndarray] = deque()
        self._lock = threading.Lock()
        self.level = 0.0
        self._started_at = 0.0

    def _callback(self, indata: np.ndarray, frames: int, time_info: object, status) -> None:  # noqa: ANN001
        if status:
            log("audio:", "статус потока:", str(status))
        block = indata[:, 0].copy()
        with self._lock:
            self._blocks.append(block)
            self._vad_blocks.append(block)
        rms = float(np.sqrt(np.mean(np.square(block))))
        self.level = min(1.0, rms * 6.0)

    def pop_block(self) -> np.ndarray | None:
        """Next recorded block for the live VAD consumer (does not affect stop())."""
        with self._lock:
            if self._vad_blocks:
                return self._vad_blocks.popleft()
        return None

    def start(self) -> None:
        import sounddevice as sd
        log("audio:", "старт стрима, устройство:", self.device)

        try:
            self._stream = sd.InputStream(
                samplerate=self.SAMPLE_RATE,
                channels=1,
                dtype="float32",
                blocksize=self.BLOCK,
                device=None if self.device in (-1, None) else int(self.device),
                callback=self._callback,
            )
            self._stream.start()
        except Exception as exc:  # PortAudio errors are strings
            raise MicError(f"микрофон недоступен: {exc}") from exc
        self._started_at = time.monotonic()
        log("audio:", "запись начата, устройство:", self.device)

    def stop(self) -> np.ndarray:
        """Stop and return the whole recording as float32 mono."""
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception as exc:
                log("audio:", "ошибка остановки:", exc)
        with self._lock:
            blocks = list(self._blocks)
            self._blocks.clear()
        self.level = 0.0
        total = sum(int(b.shape[0]) for b in blocks)
        log("audio:", "стоп стрима, блоков:", len(blocks), "сэмплов:", total)
        if not blocks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(blocks).astype(np.float32)

    @property
    def seconds(self) -> float:
        return time.monotonic() - self._started_at


def list_devices() -> list[dict]:
    """Usable input devices: [{"index": int, "name": str, "default": bool}]."""
    import sounddevice as sd

    out: list[dict] = []
    try:
        default_in = sd.default.device[0]
        for info in sd.query_devices():
            if info.get("max_input_channels", 0) >= 1:
                out.append(
                    {
                        "index": int(info["index"]),
                        "name": str(info["name"]),
                        "default": int(info["index"]) == int(default_in),
                    }
                )
    except Exception as exc:
        log("audio:", "список устройств недоступен:", exc)
    return out
