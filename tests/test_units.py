"""Netlock, config, textops, decode unit tests (no Windows needed).

Run: python tests/test_units.py
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class NetlockTest(unittest.TestCase):
    def test_blocks_and_counts(self):
        import socket

        from dic import netlock

        netlock.install()
        try:
            with self.assertRaises(OSError):
                socket.getaddrinfo("example.org", 443)
            with self.assertRaises(OSError):
                socket.create_connection(("example.org", 443))
            s = socket.socket()
            with self.assertRaises(OSError):
                s.connect(("127.0.0.1", 80))
            s.close()
            self.assertGreaterEqual(netlock.blocked_attempts(), 3)
        finally:
            netlock.uninstall()

        # after uninstall the socket must work again
        socket.socket().close()

    def test_env_flags(self):
        import os

        from dic import netlock

        netlock.install()
        try:
            self.assertEqual(os.environ.get("HF_HUB_OFFLINE"), "1")
        finally:
            netlock.uninstall()


class TextopsTest(unittest.TestCase):
    def test_polish(self):
        from dic.textops import polish

        self.assertEqual(polish("привет  мир", True, False), "Привет мир")
        self.assertEqual(polish("привет мир", True, True), "Привет мир.")
        self.assertEqual(polish("уже вопрос?", True, True), "Уже вопрос?")
        self.assertEqual(polish("   ", True, True), "")
        self.assertEqual(polish("ёлка, ель", False, False), "ёлка, ель")

    def test_no_space_before_punct(self):
        from dic.textops import polish

        self.assertEqual(polish("мама , папа", True, False), "Мама, папа")


class DecodeTest(unittest.TestCase):
    def test_ctc_greedy(self):
        from dic.decode import ctc_greedy

        # V=4, blank=0; sequence: blank a blank blank a b b blank
        lp = np.zeros((8, 4), dtype=np.float32)
        lp[:, 0] = 5.0  # default blank
        lp[1, 1] = 6.0  # a
        lp[4, 1] = 6.0  # a again -> collapsed? no: separated by blanks, kept
        lp[6, 2] = 6.0  # b
        lp[7, 2] = 6.0  # b repeat -> collapsed
        out = ctc_greedy(lp, blank=0)
        self.assertEqual(out, [1, 1, 2])

    def test_ctc_len_cut(self):
        from dic.decode import ctc_greedy

        lp = np.zeros((10, 3), dtype=np.float32)
        lp[:, 0] = 5.0
        lp[2, 1] = 9.0
        lp[8, 1] = 9.0  # beyond encoder_len=5 -> must be ignored
        out = ctc_greedy(lp, blank=0, encoder_len=5)
        self.assertEqual(out, [1])

    def test_vocab(self):
        from dic.decode import load_vocab

        # self-contained fixture instead of a hard-coded /tmp path
        with tempfile.TemporaryDirectory() as tmp:
            vocab_path = Path(tmp) / "v2_vocab.txt"
            lines = ["\u2581 0", "а 1"] + [f"x{i} {i}" for i in range(2, 33)] + ["<blk> 33"]
            vocab_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            vocab, blank = load_vocab(vocab_path)
        self.assertEqual(blank, 33)
        self.assertEqual(vocab[1], "а")
        self.assertEqual(vocab[0], " ")


class ConfigTest(unittest.TestCase):
    def test_roundtrip_and_defaults(self):
        from dic import config

        with tempfile.TemporaryDirectory() as tmp:
            orig = config.paths.settings_path
            config.paths.settings_path = lambda: Path(tmp) / "settings.json"
            try:
                cfg = config.load()
                self.assertEqual(cfg["theme"], "dark")
                cfg["theme"] = "light"
                config.save(cfg)
                cfg2 = config.load()
                self.assertEqual(cfg2["theme"], "light")
                # corrupted file falls back to defaults
                Path(tmp, "settings.json").write_text("{broken", encoding="utf-8")
                cfg3 = config.load()
                self.assertEqual(cfg3["theme"], "dark")
            finally:
                config.paths.settings_path = orig


class FeaturesTest(unittest.TestCase):
    def test_shapes(self):
        from dic.features import features, mel_filterbank, batch_features

        fb = mel_filterbank()
        self.assertEqual(fb.shape, (201, 64))
        wav = np.random.default_rng(1).standard_normal(16000).astype(np.float32)
        feat, t = features(wav)
        self.assertEqual(feat.shape, (64, t))
        self.assertEqual(t, 101)  # 1s -> 100 hop frames + 1
        bfeat, blens = batch_features([wav, wav[: 16000 // 2]])
        self.assertEqual(bfeat.shape[0], 2)
        self.assertEqual(int(blens[1]), 51)

    def test_values_finite(self):
        from dic.features import features

        wav = np.random.default_rng(2).standard_normal(8000).astype(np.float32)
        feat, _ = features(wav)
        self.assertTrue(np.isfinite(feat).all())
        self.assertGreater(float(feat.max()), 0.0)


class DownloadTest(unittest.TestCase):
    def test_plan_rnnt_int8(self):
        from dic.downloader import BASE_URL, build_plan

        plan = build_plan("rnnt-int8")
        names = [p["name"] for p in plan]
        self.assertEqual(names, [
            "v2_vocab.txt",
            "v2_rnnt_encoder.int8.onnx",
            "v2_rnnt_decoder.int8.onnx",
            "v2_rnnt_joint.int8.onnx",
            "config.json",
        ])
        self.assertTrue(all(p["url"].startswith(BASE_URL) for p in plan))
        self.assertTrue(plan[-1]["optional"])

    def test_plan_ctc_and_unknown(self):
        from dic.downloader import build_plan

        self.assertIn("v2_ctc.onnx", [p["name"] for p in build_plan("ctc-fp32")])
        with self.assertRaises(ValueError):
            build_plan("no-such-variant")

    def test_download_local_and_skip_existing(self):
        from dic.downloader import download_plan

        with tempfile.TemporaryDirectory() as tmp:
            src, dest = Path(tmp) / "src", Path(tmp) / "dest"
            src.mkdir()
            (src / "v2_vocab.txt").write_text("▁ 0\n<blk> 33\n", encoding="utf-8")
            (src / "model.onnx").write_bytes(b"\x00\x01" * 1000)
            plan = [
                {"name": "v2_vocab.txt", "url": src.as_uri() + "/v2_vocab.txt", "optional": False},
                {"name": "model.onnx", "url": src.as_uri() + "/model.onnx", "optional": False},
                {"name": "missing.json", "url": src.as_uri() + "/missing.json", "optional": True},
            ]
            events = []
            download_plan(dest, plan, progress=events.append)
            self.assertEqual((dest / "model.onnx").read_bytes(), b"\x00\x01" * 1000)
            self.assertTrue(any(e["state"] == "skipped" and e["file"] == "missing.json" for e in events))
            # second run: existing files are skipped, not re-downloaded
            events.clear()
            download_plan(dest, plan, progress=events.append)
            self.assertTrue(any(e["state"] == "skipped" and e["file"] == "model.onnx" for e in events))

    def test_write_status_retries_replace(self):
        # Windows: os.replace over a file the UI is polling can get
        # PermissionError; write_status must retry, not raise on 1st clash.
        import json as _json
        from unittest import mock

        from dic import downloader

        with tempfile.TemporaryDirectory() as tmp:
            status = Path(tmp) / ".download-status.json"
            real_replace = downloader.os.replace
            calls = {"n": 0}

            def flaky(src, dst):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise PermissionError("locked by UI poll")
                return real_replace(src, dst)

            with mock.patch.object(downloader.os, "replace", flaky):
                downloader.write_status(status, {"state": "done"})
            self.assertEqual(_json.loads(status.read_text(encoding="utf-8"))["state"], "done")
            self.assertGreaterEqual(calls["n"], 2)

    def test_emit_swallows_progress_errors(self):
        from dic.downloader import _emit

        def boom(_data):
            raise PermissionError("status locked")

        _emit(boom, {"state": "downloading"})  # must not raise


if __name__ == "__main__":
    unittest.main(verbosity=2)
