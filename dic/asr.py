"""GigaAM-v2 ONNX engine: scan model folder, load sessions, transcribe.

Supported layout (identical to the Hugging Face repo istupakov/gigaam-v2-onnx):

    models/
      v2_vocab.txt
      config.json                 (optional)
      v2_ctc.onnx                 or  v2_ctc.int8.onnx
      v2_rnnt_encoder.onnx        or  v2_rnnt_encoder.int8.onnx
      v2_rnnt_decoder.onnx        or  v2_rnnt_decoder.int8.onnx
      v2_rnnt_joint.onnx          or  v2_rnnt_joint.int8.onnx

The app downloads the best variant with one button (a separate short-lived
process — see downloader.py); a user may also drop lighter files here by
hand. Anything present is picked up automatically, full precision first.
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import features as feats
from .decode import ctc_greedy, ids_to_text, load_vocab, RnntGreedy
from .log import log

CTC_STEM = "v2_ctc"
RNNT_STEMS = {"encoder": "v2_rnnt_encoder", "decoder": "v2_rnnt_decoder", "joint": "v2_rnnt_joint"}
VOCAB_NAME = "v2_vocab.txt"
CONFIG_NAME = "config.json"


@dataclass(frozen=True)
class ModelInfo:
    kind: str          # "rnnt" | "ctc"
    precision: str     # "int8" | "fp32"
    path: Path

    @property
    def label(self) -> str:
        name = "RNN-T" if self.kind == "rnnt" else "CTC"
        return f"GigaAM-v2 {name} ({self.precision})"


def _pick(names: list[str], stem: str) -> Path | None:
    """Prefer the full-precision file: качество важнее, int8 — только если полной нет."""
    fp32 = next((n for n in names if n == f"{stem}.onnx"), None)
    int8 = next((n for n in names if n == f"{stem}.int8.onnx"), None)
    first = fp32 or int8
    return Path(first) if first else None


def scan_models(models_dir: Path) -> list[ModelInfo]:
    """Find usable GigaAM-v2 model files in the folder."""
    try:
        names = [p.name for p in models_dir.iterdir() if p.is_file()]
    except OSError:
        return []
    found: list[ModelInfo] = []
    if VOCAB_NAME not in names:
        return found
    base = models_dir
    ctc = _pick(names, CTC_STEM)
    if ctc:
        found.append(ModelInfo("ctc", "int8" if ctc.stem.endswith(".int8") else "fp32", base / ctc))
    enc = _pick(names, RNNT_STEMS["encoder"])
    dec = _pick(names, RNNT_STEMS["decoder"])
    joint = _pick(names, RNNT_STEMS["joint"])
    if enc and dec and joint:
        precision = "int8" if enc.stem.endswith(".int8") else "fp32"
        found.append(ModelInfo("rnnt", precision, base / enc))
    return found


def _session(model_path: Path, threads: int):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.log_severity_level = 3
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    if threads > 0:
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
    return ort.InferenceSession(str(model_path), options, providers=["CPUExecutionProvider"])


def _rank3_float(inputs) -> object:
    return next(i for i in inputs if i.type == "tensor(float)" and len(i.shape) == 3)


def _rank1_int64(inputs) -> object:
    return next(i for i in inputs if i.type == "tensor(int64)" and len(i.shape) == 1)


class AsrEngine:
    """One loaded GigaAM model; thread-safe for sequential transcribe calls."""

    def __init__(self, model: ModelInfo, threads: int = 0):
        self.info = model
        folder = model.path.parent
        self.vocab, self.blank = load_vocab(folder / VOCAB_NAME)
        self.max_tokens_per_step = 10
        cfg_path = folder / CONFIG_NAME
        if cfg_path.exists():
            try:
                cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                self.max_tokens_per_step = int(cfg.get("max_tokens_per_step", 10))
            except (OSError, json.JSONDecodeError, ValueError):
                pass
        self.threads = threads or min(os.cpu_count() or 4, 8)

        self._kind = model.kind
        if model.kind == "ctc":
            self._model = _session(model.path, self.threads)
            m_in = self._model.get_inputs()
            self._feat_in = _rank3_float(m_in)
            self._len_in = _rank1_int64(m_in)
            self._out_name = self._model.get_outputs()[0].name
        else:
            self._encoder = _session(model.path, self.threads)
            names = {p.name: p for p in folder.iterdir()}

            def head(stem: str) -> Path:
                suffix = ".int8.onnx" if model.precision == "int8" else ".onnx"
                other = ".onnx" if model.precision == "int8" else ".int8.onnx"
                return names.get(stem + suffix) or names.get(stem + other) or (
                    (_ for _ in ()).throw(FileNotFoundError(f"{stem}{suffix} не найден"))
                )

            self._decoder = _session(head("v2_rnnt_decoder"), self.threads)
            self._joint = _session(head("v2_rnnt_joint"), self.threads)
            self._rnnt = RnntGreedy(self._decoder, self._joint, self.blank, self.max_tokens_per_step)
            e_in = self._encoder.get_inputs()
            self._audio_in = _rank3_float(e_in)
            self._elen_in = _rank1_int64(e_in)
            out_names = [o.name for o in self._encoder.get_outputs()]
            self._enc_out = out_names[0]
            self._enc_len = out_names[1]
        log("asr:", "загружена модель", model.label, "нитей:", self.threads)

    def transcribe(self, wav: np.ndarray) -> str:
        """Waveform float32 mono 16 kHz -> recognised text."""
        wav = np.asarray(wav, dtype=np.float32).reshape(-1)
        if wav.size < 1600:  # shorter than 0.1 s - nothing to recognise
            return ""
        if self._kind == "ctc":
            feat, feat_len = feats.features(wav)
            (log_probs,) = self._model.run(
                [self._out_name],
                {self._feat_in.name: feat[None, :, :], self._len_in.name: np.asarray([feat_len], dtype=np.int64)},
            )
            ids = ctc_greedy(log_probs[0], self.blank, feat_len)
        else:
            feat, feat_len = feats.features(wav)
            encoded, encoded_len = self._encoder.run(
                [self._enc_out, self._enc_len],
                {self._audio_in.name: feat[None, :, :], self._elen_in.name: np.asarray([feat_len], dtype=np.int64)},
            )
            enc_mat = encoded[0].transpose(1, 0)  # [D, T] -> [T, D]
            enc_len = min(int(encoded_len[0]), enc_mat.shape[0])
            ids = self._rnnt.decode(enc_mat, enc_len)
        text = ids_to_text(ids, self.vocab).strip()
        return " ".join(text.split())

    def warmup(self) -> None:
        try:
            self.transcribe(np.zeros(int(feats.SAMPLE_RATE * 0.5), dtype=np.float32))
        except Exception as exc:  # warmup must never crash the app
            log("asr:", "warmup пропущен:", exc)
