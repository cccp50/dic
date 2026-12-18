"""Log-mel features for GigaAM-v2, computed in pure NumPy.

Bit-exact with torchaudio MelSpectrogram as configured by GigaAM:
sr=16000, n_fft=400, hop=160, 64 HTK mel bins, no filter normalisation,
center padding by reflect, periodic Hann window, natural log of the
power spectrogram clamped into [1e-9, 1e9].
"""

import numpy as np

SAMPLE_RATE = 16000
N_FFT = 400
HOP = 160
N_MELS = 64
CLAMP_MIN = 1e-9
CLAMP_MAX = 1e9

_hz_to_mel = lambda hz: 2595.0 * np.log10(1.0 + np.asarray(hz, dtype=np.float64) / 700.0)
_mel_to_hz = lambda mel: 700.0 * (10.0 ** (np.asarray(mel, dtype=np.float64) / 2595.0) - 1.0)

_window = np.hanning(N_FFT + 1)[:-1].astype(np.float32)

_fbanks_cache: dict[tuple[int, int, int, int], np.ndarray] = {}


def mel_filterbank(sr: int = SAMPLE_RATE, n_fft: int = N_FFT, n_mels: int = N_MELS, fmax: int | None = None) -> np.ndarray:
    """HTK mel filterbank, torchaudio-compatible (norm=None, mel_scale='htk').

    Returns (n_fft // 2 + 1, n_mels) float64 matrix.
    """
    key = (sr, n_fft, n_mels, fmax or 0)
    if key in _fbanks_cache:
        return _fbanks_cache[key]
    n_freqs = n_fft // 2 + 1
    freqs = np.linspace(0.0, sr / 2.0, n_freqs)
    m_min, m_max = _hz_to_mel(0.0), _hz_to_mel(fmax if fmax is not None else sr / 2.0)
    m_pts = np.linspace(m_min, m_max, n_mels + 2)
    f_pts = _mel_to_hz(m_pts)

    fb = np.zeros((n_freqs, n_mels), dtype=np.float64)
    for i in range(n_mels):
        left, center, right = f_pts[i], f_pts[i + 1], f_pts[i + 2]
        up = (freqs - left) / max(center - left, 1e-10) * ((freqs >= left) & (freqs <= center))
        down = (right - freqs) / max(right - center, 1e-10) * ((freqs >= center) & (freqs <= right))
        fb[:, i] = np.maximum(up, down)
    _fbanks_cache[key] = fb
    return fb


def features(wav: np.ndarray) -> tuple[np.ndarray, int]:
    """Waveform (float32, mono, 16 kHz) -> (features [n_mels, T] float32, T)."""
    wav = np.asarray(wav, dtype=np.float32).reshape(1, -1)
    padded = np.pad(wav, ((0, 0), (N_FFT // 2, N_FFT // 2)), mode="reflect")
    frames = np.lib.stride_tricks.sliding_window_view(padded, N_FFT, axis=1)[:, ::HOP]
    frames = frames * _window
    spectrum = np.abs(np.fft.rfft(frames, N_FFT)).astype(np.float32) ** 2
    mel = np.matmul(spectrum, mel_filterbank().astype(np.float32))
    log_mel = np.log(np.clip(mel, CLAMP_MIN, CLAMP_MAX)).astype(np.float32)
    return log_mel[0].transpose(1, 0).copy(), log_mel.shape[1]


def batch_features(wavs: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """List of waveforms -> (features [B, n_mels, T], lengths [B] int64).

    All waveforms are padded to the longest one; lengths give the number of
    valid frames per item.
    """
    lens = [w.shape[0] for w in wavs]
    longest = max(lens)
    padded = np.zeros((len(wavs), longest), dtype=np.float32)
    for i, w in enumerate(wavs):
        padded[i, : w.shape[0]] = w
    padded = np.pad(padded, ((0, 0), (N_FFT // 2, N_FFT // 2)), mode="reflect")
    frames = np.lib.stride_tricks.sliding_window_view(padded, N_FFT, axis=1)[:, ::HOP]
    frames = frames * _window
    spectrum = np.abs(np.fft.rfft(frames, N_FFT)).astype(np.float32) ** 2
    mel = np.matmul(spectrum, mel_filterbank().astype(np.float32))
    log_mel = np.log(np.clip(mel, CLAMP_MIN, CLAMP_MAX)).astype(np.float32)
    lengths = (np.asarray(lens, dtype=np.int64) // HOP + 1).astype(np.int64)
    lengths = np.minimum(lengths, log_mel.shape[1])
    return log_mel.transpose(0, 2, 1), lengths
