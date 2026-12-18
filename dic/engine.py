"""Dictation engine: keys -> recording -> VAD -> GigaAM -> text insertion.

One mode only: hold a key to record, release to stop and transcribe.
"""

import threading
import time

import numpy as np
from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from . import config, inject, sounds, textops
from .asr import AsrEngine, ModelInfo, scan_models
from .audio import MicError, MicRecorder
from .hotkeys import HotkeyServer
from .log import log
from .vad import VadStream

ST_IDLE = "idle"
ST_REC = "rec"
ST_PROC = "proc"

SPEECH_THRESHOLD = 0.5


class Engine(QObject):
    stateChanged = pyqtSignal(str)
    levelChanged = pyqtSignal(float)
    resultReady = pyqtSignal(str)
    notice = pyqtSignal(str, str)  # title, text
    modelStateChanged = pyqtSignal(str)  # "loading" | "ready" | "missing"

    def __init__(self) -> None:
        super().__init__()
        self.state = ST_IDLE
        self.cfg = config.load()
        self._recorder: MicRecorder | None = None
        self._lock = threading.RLock()
        self._asr: AsrEngine | None = None
        self._asr_state = "missing"  # missing | loading | ready
        self._asr_key = None
        self._vad_trim: VadStream | None = None
        self._hotkeys: HotkeyServer | None = None
        self._max_timer: threading.Timer | None = None
        self._level_timer = QTimer(self)
        self._level_timer.setInterval(33)
        self._level_timer.timeout.connect(self._poll_level)

        self._load_model_async()
        self._start_hotkeys()

    # --- model -------------------------------------------------------------

    @property
    def asr_state(self) -> str:
        return self._asr_state

    def _model_key(self) -> tuple:
        return (self.cfg.get("model_choice", "auto"), self.cfg.get("asr_threads", 0))

    def _load_model_async(self) -> None:
        key = self._model_key()
        if key == self._asr_key and self._asr_state == "ready":
            return
        self._asr_key = key
        self._asr = None
        self._asr_state = "loading"
        self.modelStateChanged.emit("loading")
        threading.Thread(target=self._load_model_sync, daemon=True).start()

    def _load_model_sync(self) -> None:
        try:
            found = scan_models(self._models_dir())
            if not found:
                self._asr_state = "missing"
                self.modelStateChanged.emit("missing")
                log("asr:", "модели в папке models/ не найдены")
                return
            choice = self.cfg.get("model_choice", "auto")
            by_kind = {m.kind: m for m in found}
            model = by_kind.get(choice) if choice in ("rnnt", "ctc") else None
            if model is None:
                model = by_kind.get("rnnt") or by_kind.get("ctc")
            threads = int(self.cfg.get("asr_threads", 0) or 0)
            engine = AsrEngine(model, threads=threads)
            engine.warmup()
            self._asr = engine
            self._asr_state = "ready"
            self.modelStateChanged.emit("ready")
            log("asr:", "готова:", engine.info.label)
        except Exception as exc:
            self._asr_state = "missing"
            self.modelStateChanged.emit("missing")
            log("asr:", "ошибка загрузки:", exc)

    def _models_dir(self):
        from . import paths

        return paths.models_dir()

    def reload_model(self) -> None:
        self._asr_key = None
        self._load_model_async()

    # --- hotkeys -----------------------------------------------------------

    def _start_hotkeys(self) -> None:
        self._hotkeys = HotkeyServer(
            ptt_key=self.cfg.get("ptt_key", "rctrl"),
            on_ptt_start=lambda: self.start(),
            on_ptt_stop=lambda _ms: self.stop(),
        )
        self._hotkeys.start()

    def update_hotkeys(self, ptt_key: str) -> None:
        if self._hotkeys:
            self._hotkeys.stop()
        self.cfg["ptt_key"] = ptt_key
        self._start_hotkeys()

    def hotkeys_alive(self) -> bool:
        return bool(self._hotkeys and self._hotkeys.running)

    # --- state -------------------------------------------------------------

    def _set_state(self, state: str) -> None:
        self.state = state
        self.stateChanged.emit(state)

    def _poll_level(self) -> None:
        if self.state == ST_REC and self._recorder is not None:
            self.levelChanged.emit(self._recorder.level)

    # --- recording -----------------------------------------------------------

    def start(self) -> None:
        with self._lock:
            if self.state != ST_IDLE:
                log("engine:", "start проигнорирован, состояние:", self.state)
                return
            if self._asr_state != "ready":
                if self._asr_state == "loading":
                    self.notice.emit("Модель грузится", "Пару секунд — модель ещё загружается.")
                else:
                    self.notice.emit("Модель не найдена", "Скачайте модель в настройках.")
                return
            try:
                recorder = MicRecorder(device=int(self.cfg.get("mic_device", -1)))
                recorder.start()
            except MicError as exc:
                self.notice.emit("Микрофон", str(exc))
                if self.cfg.get("sounds", True):
                    sounds.play("error")
                return
            self._recorder = recorder
            self._set_state(ST_REC)
            log("engine:", "запись начата")
            if self.cfg.get("sounds", True):
                sounds.play("start")
            self._level_timer.start()

            limit_s = float(self.cfg.get("max_record_s", 120))
            self._max_timer = threading.Timer(limit_s, lambda: self.stop())
            self._max_timer.daemon = True
            self._max_timer.start()

    def stop(self) -> None:
        with self._lock:
            if self.state != ST_REC:
                log("engine:", "stop проигнорирован, состояние:", self.state)
                return
            if self._max_timer:
                self._max_timer.cancel()
                self._max_timer = None
            recorder, self._recorder = self._recorder, None
            wav = recorder.stop() if recorder else np.zeros(0, dtype=np.float32)
            self._set_state(ST_PROC)
            log("engine:", "запись остановлена, сэмплов:", int(wav.shape[0]))
            if self.cfg.get("sounds", True):
                sounds.play("stop")
        self._level_timer.stop()
        self.levelChanged.emit(0.0)

        min_ms = int(self.cfg.get("min_record_ms", 350))
        if wav.shape[0] < int(min_ms * 16):
            log("engine:", "запись слишком короткая, игнорируем:", int(wav.shape[0]), "сэмплов")
            self._finish_idle()
            return
        log("engine:", "запуск распознавания, сэмплов:", int(wav.shape[0]))
        threading.Thread(target=self._transcribe_worker, args=(wav,), daemon=True).start()

    def _finish_idle(self) -> None:
        self._set_state(ST_IDLE)

    # --- transcription ---------------------------------------------------------

    def _transcribe_worker(self, wav: np.ndarray) -> None:
        try:
            cfg = config.load()
            asr = self._asr
            if asr is None:
                self.notice.emit("Модель не найдена", "Скачайте модель в настройках.")
                self._finish_idle()
                return
            if cfg.get("vad_trim", True):
                try:
                    if self._vad_trim is None:
                        self._vad_trim = VadStream()
                    wav = self._vad_trim.trim(wav)
                except FileNotFoundError as exc:
                    log("vad:", exc)
            text = asr.transcribe(wav)
            if not text.strip():
                log("engine:", "распознавание вернуло пустой текст")
                self.notice.emit("Тишина", "Речь не разобрана.")
                if cfg.get("sounds", True):
                    sounds.play("error")
                self._finish_idle()
                return
            text = textops.polish(text, capitalize=cfg.get("capitalize", True), final_period=cfg.get("final_period", False))
            # плашка начинает печатать текст посимвольно — вслед за вставкой
            self.resultReady.emit(text)
            method = cfg.get("insert_method", "type")
            if method == "type":
                inject.type_text(text)
            else:
                old = inject.get_clipboard_text() if cfg.get("restore_clipboard", True) else None
                inject.paste_text(text, paste_delay_ms=int(cfg.get("paste_delay_ms", 120)))
                if cfg.get("restore_clipboard", True):
                    delay = int(cfg.get("restore_delay_ms", 700)) / 1000.0
                    threading.Timer(delay, lambda: inject.restore_clipboard_text(old)).start()
            if cfg.get("sounds", True):
                sounds.play("done")
        except Exception as exc:
            log("engine:", "ошибка распознавания:", exc)
            self.notice.emit("Ошибка", f"Не получилось: {exc}")
            if cfg.get("sounds", True):
                sounds.play("error")
        finally:
            self._finish_idle()

    # --- settings -----------------------------------------------------------

    def apply_settings(self, cfg: dict) -> None:
        old_model_key = self._model_key()
        old_hotkey = self.cfg.get("ptt_key")
        self.cfg = dict(cfg)
        config.save(cfg)
        new_hotkey = cfg.get("ptt_key")
        if new_hotkey != old_hotkey:
            self.update_hotkeys(new_hotkey)
        # reload if the choice changed, or if models were dropped in while missing
        if (cfg.get("model_choice"), cfg.get("asr_threads")) != old_model_key or self._asr_state == "missing":
            self._load_model_async()

    def shutdown(self) -> None:
        if self._hotkeys:
            self._hotkeys.stop()
        if self._max_timer:
            self._max_timer.cancel()
        if self.state == ST_REC and self._recorder:
            try:
                self._recorder.stop()
            except Exception:
                pass
