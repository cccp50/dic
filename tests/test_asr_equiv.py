"""Equivalence tests: dic's pipeline vs the reference onnx-asr package.

Validates against the real int8 models downloaded to /tmp/gigaam:
  1. mel filterbank matrix is bit-identical to the shipped one;
  2. log-mel features match the reference numpy preprocessor;
  3. full transcribe output (CTC and RNN-T) is token-identical.

Run:  python tests/test_asr_equiv.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dic import features as feats  # noqa: E402
from dic.asr import AsrEngine, ModelInfo  # noqa: E402

MODELS = Path("/tmp/gigaam")
RNG = np.random.default_rng(20261216)


def reference_wav(seconds: float, seed: int) -> np.ndarray:
    """Speech-like synthetic audio: formant sines over a pitch contour."""
    rng = np.random.default_rng(seed)
    n = int(16000 * seconds)
    t = np.arange(n) / 16000.0
    f0 = 120 + 60 * np.sin(2 * np.pi * 0.7 * t) + rng.normal(0, 5, n)
    f0 = np.clip(f0, 60, 300)
    phase = 2 * np.pi * np.cumsum(f0) / 16000.0
    wav = np.zeros(n, dtype=np.float64)
    for k, amp in ((1, 1.0), (2, 0.55), (3, 0.35), (4, 0.2), (5, 0.12)):
        wav += amp * np.sin(phase * k)
    env = 0.5 * (1 + np.sign(np.sin(2 * np.pi * 1.3 * t)))
    wav = wav * env
    wav += rng.normal(0, 0.02, n)
    peak = np.max(np.abs(wav)) or 1.0
    return (wav / peak * 0.7).astype(np.float32)


def main() -> None:
    import onnx_asr
    from onnx_asr.preprocessors.numpy_preprocessor import GigaamPreprocessorNumpy

    # --- 1. filterbank -----------------------------------------------------
    with np.load(
        str(Path(__import__("onnx_asr").__file__).parent / "preprocessors" / "data" / "fbanks.npz")
    ) as data:
        ref_fbank = data["gigaam_v2"]
    my_fbank = feats.mel_filterbank().astype(np.float32)
    assert ref_fbank.shape == my_fbank.shape, (ref_fbank.shape, my_fbank.shape)
    diff = np.abs(ref_fbank - my_fbank).max()
    print(f"filterbank max abs diff: {diff:.3e}")
    assert diff < 1e-5, "filterbank mismatch"

    # --- 2. features -------------------------------------------------------
    wavs = [reference_wav(s, seed) for s, seed in ((2.3, 1), (2.3, 2), (2.3, 3))]
    ref = GigaamPreprocessorNumpy("gigaam_v2")
    lens = np.asarray([w.shape[0] for w in wavs], dtype=np.int64)
    ref_feats, ref_lens = ref(np.stack(wavs), lens)
    for i, w in enumerate(wavs):
        my_feat, my_len = feats.features(w)
        assert my_len == int(ref_lens[i]), (my_len, ref_lens[i])
        d = np.abs(my_feat - ref_feats[i, :, : my_len]).max()
        print(f"features[{i}] shape={my_feat.shape} max abs diff: {d:.3e}")
        assert d < 1e-4, "feature mismatch"

    # --- 3. full recognition ----------------------------------------------
    wavs = [reference_wav(s, seed) for s, seed in ((2.3, 1), (4.7, 2), (1.1, 3))]

    for kind in ("ctc", "rnnt"):
        mine = AsrEngine(
            ModelInfo(
                kind,
                "int8",
                MODELS / (f"v2_{kind}.int8.onnx" if kind == "ctc" else "v2_rnnt_encoder.int8.onnx"),
            ),
            threads=4,
        )
        theirs = onnx_asr.load_model(f"gigaam-v2-{kind}", MODELS, quantization="int8")
        for i, w in enumerate(wavs):
            text_mine = mine.transcribe(w)
            text_ref = theirs.recognize(w)
            status = "MATCH" if text_mine == text_ref else "DIFF"
            print(f"[{kind}] wav{i}: {status} | mine={text_mine!r} | ref={text_ref!r}")
            assert text_mine == text_ref, f"{kind} decode mismatch"
    print("ALL EQUIVALENCE TESTS PASSED")


if __name__ == "__main__":
    main()
