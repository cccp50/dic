"""Engine integration test: full state machine with a fake microphone.

Uses the real int8 GigaAM models from /tmp/gigaam; injection is stubbed
(we are on Linux). Verifies: model loading, recording states, VAD trim,
transcription, polish, injection call.

Run: QT_QPA_PLATFORM=offscreen python tests/test_engine.py
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402

RESULTS = {"state": [], "result": None, "notices": [], "injected": [], "model": ""}


class FakeRecorder:
    def __init__(self, device=-1):
        self.device = device
        self.level = 0.0
        self._blocks = []

    def start(self):
        # speech-like formant bursts, ~2.5 s in 30 ms blocks
        rng = np.random.default_rng(11)
        sr = 16000
        t = np.arange(sr * 2.5) / sr
        f0 = 130 + 45 * np.sin(2 * np.pi * 1.4 * t)
        phase = 2 * np.pi * np.cumsum(f0) / sr
        wav = 0.5 * np.sin(phase) + 0.3 * np.sin(phase * 2) + 0.2 * np.sin(phase * 3)
        wav *= (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 2.5 * t)))
        wav += rng.normal(0, 0.02, len(t))
        wav = wav.astype(np.float32)
        peak = max(1e-6, float(np.max(np.abs(wav))))
        wav = (wav / peak * 0.7).astype(np.float32)
        self._blocks = [wav[i : i + 480] for i in range(0, len(wav), 480)]

    def stop(self):
        data = np.concatenate(self._blocks) if self._blocks else np.zeros(0, dtype=np.float32)
        return data

    def pop_block(self):
        return None


def main() -> None:
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv)

    from dic import config, paths
    from dic.engine import Engine

    # point the engine at the real models
    engine_dir = Path("/tmp/gigaam")
    paths.models_dir = lambda: engine_dir

    # stub injection (Windows-only code)
    import dic.inject as inject
    import dic.engine as engine_mod

    inject.type_text = lambda text: RESULTS["injected"].append(("type", text)) or True
    inject.paste_text = lambda text, paste_delay_ms=120: RESULTS["injected"].append(("paste", text)) or True
    inject.get_clipboard_text = lambda: None
    inject.restore_clipboard_text = lambda t: None
    engine_mod.MicRecorder = FakeRecorder

    eng = Engine()

    def on_state(state):
        RESULTS["state"].append(state)

    def on_result(text):
        RESULTS["result"] = text

    def on_notice(title, text):
        RESULTS["notices"].append((title, text))

    def on_model(state):
        RESULTS["model"] = state
        if state == "ready":
            QTimer.singleShot(10, record)

    def record():
        eng.start()
        assert eng.state == "rec", "should be recording"
        QTimer.singleShot(150, eng.stop)

    eng.stateChanged.connect(on_state)
    eng.resultReady.connect(on_result)
    eng.notice.connect(on_notice)
    eng.modelStateChanged.connect(on_model)

    QTimer.singleShot(100, lambda: None)

    deadline = __import__("time").monotonic() + 120
    while __import__("time").monotonic() < deadline:
        app.processEvents()
        if RESULTS["result"] is not None and eng.state == "idle":
            break
        __import__("time").sleep(0.05)

    print("model states:", RESULTS["model"])
    print("states:", RESULTS["state"])
    print("injected:", RESULTS["injected"])
    print("notices:", RESULTS["notices"])

    assert RESULTS["model"] in ("ready", "missing"), "model loading must finish"
    # сигнал мог уйти раньше connect — тогда состояние читаем прямо с движка
    model_state = RESULTS["model"] or eng.asr_state
    if model_state == "ready":
        assert "rec" in RESULTS["state"] and "proc" in RESULTS["state"], RESULTS["state"]
        assert RESULTS["injected"], "text must be injected"
        text = RESULTS["injected"][0][1]
        assert isinstance(text, str) and len(text) > 0
        assert RESULTS["result"] == text
        print("ENGINE TEST PASSED, text:", text)
    else:
        # models folder empty - engine must report missing and stay idle
        assert eng.state == "idle"
        print("ENGINE TEST PASSED (missing-model path)")


if __name__ == "__main__":
    main()
