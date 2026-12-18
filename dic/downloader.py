"""Optional model downloader: runs ONLY in a separate short-lived process.

The main Dic process stays sealed by netlock. This module is entered via
``Dic.exe --download-model <dest> <variant> <status_file>`` (or the same
args to dic.pyw from source) BEFORE netlock is installed, and does exactly
one job: fetch a fixed whitelist of GigaAM-v2 ONNX files from the fixed
Hugging Face repo into the models folder. It never takes a URL from the
user or from the main process beyond the variant key.

Progress is reported through a small JSON status file that the UI polls.

Manual download (browser) remains fully supported - see models/README.txt.
"""

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

import ctypes
import ctypes.wintypes as wt

BASE_URL = "https://huggingface.co/istupakov/gigaam-v2-onnx/resolve/main"

_MODEL_DOWNLOAD_MUTEX = "Local\\Dic.ModelDownload.v1"


def _acquire_model_download_lock() -> bool:
    """Only one model-download subprocess at a time - repeated button clicks
    must not launch several concurrent downloads."""
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.GetLastError.restype = ctypes.c_uint32
        handle = kernel32.CreateMutexW(None, False, _MODEL_DOWNLOAD_MUTEX)
        if not handle:
            return False
        return kernel32.GetLastError() != 183
    except Exception:
        return True

_VOCAB = "v2_vocab.txt"
_CONFIG = "config.json"  # optional: max_tokens_per_step for RNN-T

# variant key -> (label, required files, approx total MB for the label)
VARIANTS: dict[str, tuple[str, list[str], int]] = {
    "rnnt-int8": (
        "RNN-T, int8 (~238 МБ)",
        ["v2_rnnt_encoder.int8.onnx", "v2_rnnt_decoder.int8.onnx", "v2_rnnt_joint.int8.onnx"],
        238,
    ),
    "ctc-int8": ("CTC, int8 (~236 МБ, быстрее)", ["v2_ctc.int8.onnx"], 236),
    "rnnt-fp32": (
        "RNN-T, полные файлы (~937 МБ)",
        ["v2_rnnt_encoder.onnx", "v2_rnnt_decoder.onnx", "v2_rnnt_joint.onnx"],
        937,
    ),
    "ctc-fp32": ("CTC, полные файлы (~933 МБ)", ["v2_ctc.onnx"], 933),
}

# Одна модель по умолчанию — самая качественная: RNN-T в полной точности.
# Вариативность остаётся для тех, кто кладёт файлы в models/ сам
# (int8 или CTC — легче и быстрее, чуть проще).
BEST_VARIANT = "rnnt-fp32"


def best_label() -> str:
    _label, _files, mb = VARIANTS[BEST_VARIANT]
    return f"GigaAM-v2 RNN-T, полная (~{mb} МБ)"

CHUNK = 256 * 1024


class DownloadError(RuntimeError):
    pass


def build_plan(variant: str, base_url: str = BASE_URL) -> list[dict]:
    """Ordered download plan for a variant: required files + optional config."""
    if variant not in VARIANTS:
        raise ValueError(f"неизвестный вариант модели: {variant!r}")
    _label, files, _mb = VARIANTS[variant]
    plan = [{"name": _VOCAB, "url": f"{base_url}/{_VOCAB}", "optional": False}]
    plan += [{"name": n, "url": f"{base_url}/{n}", "optional": False} for n in files]
    plan.append({"name": _CONFIG, "url": f"{base_url}/{_CONFIG}", "optional": True})
    return plan


def write_status(path: Path, data: dict) -> None:
    """Atomically rewrite the progress JSON the UI polls.

    Windows refuses os.replace() over a file that is momentarily open in
    the polling UI, and two writers must not share one tmp name - hence a
    per-process tmp file plus a few replace retries.
    """
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    last: OSError | None = None
    for attempt in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError as exc:
            last = exc
            time.sleep(0.05 * (attempt + 1))
    tmp.unlink(missing_ok=True)
    if last is not None:
        raise last


def _emit(progress, data: dict) -> None:
    """Report progress; a status-write failure must never abort a download."""
    if progress is None:
        return
    try:
        progress(data)
    except Exception:
        pass


def download_plan(dest_dir: Path, plan: list[dict], progress=None) -> None:
    """Download every plan entry into dest_dir (existing files are skipped)."""
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    for index, entry in enumerate(plan):
        name = entry["name"]
        dest = dest_dir / name
        if dest.exists() and dest.stat().st_size > 0:
            _emit(progress, {
                "state": "skipped", "file": name,
                "done_bytes": dest.stat().st_size, "total_bytes": dest.stat().st_size,
                "index": index, "count": len(plan),
            })
            continue
        part = dest_dir / (name + ".part")
        _emit(progress, {
            "state": "downloading", "file": name,
            "done_bytes": 0, "total_bytes": 0, "index": index, "count": len(plan),
        })
        try:
            with urllib.request.urlopen(entry["url"], timeout=60) as resp:  # noqa: S310 - fixed HF URL
                total = int(resp.headers.get("Content-Length") or 0)
                done = 0
                with open(part, "wb") as fh:
                    while True:
                        chunk = resp.read(CHUNK)
                        if not chunk:
                            break
                        fh.write(chunk)
                        done += len(chunk)
                        _emit(progress, {
                            "state": "downloading", "file": name,
                            "done_bytes": done, "total_bytes": total,
                            "index": index, "count": len(plan),
                        })
            os.replace(part, dest)
        except (OSError, urllib.error.URLError) as exc:
            part.unlink(missing_ok=True)
            if entry.get("optional"):
                _emit(progress, {
                    "state": "skipped", "file": name,
                    "done_bytes": 0, "total_bytes": 0, "index": index, "count": len(plan),
                    "message": f"не обязателен, пропущен ({exc})",
                })
                continue
            raise DownloadError(f"не удалось скачать {name}: {exc}") from exc


def main_cli(argv: list[str]) -> int:
    """Entry point for the download subprocess: <dest_dir> <variant> <status_file>."""
    if len(argv) != 3:
        print("usage: --download-model <dest_dir> <variant> <status_file>")
        return 2
    dest_dir, variant, status_file = Path(argv[0]), argv[1], Path(argv[2])

    def report(data: dict) -> None:
        try:
            write_status(status_file, data)
        except OSError:
            pass  # status is cosmetic; the exit code still tells the truth

    if not _acquire_model_download_lock():
        report({"state": "error", "message": "загрузка уже идёт в другом окне"})
        return 3

    try:
        plan = build_plan(variant)
    except ValueError as exc:
        report({"state": "error", "message": str(exc)})
        return 2

    try:
        download_plan(dest_dir, plan, progress=report)
    except Exception as exc:  # reported to the UI through the status file
        report({"state": "error", "message": str(exc)})
        return 1
    report({"state": "done", "message": "модель скачана"})
    return 0
