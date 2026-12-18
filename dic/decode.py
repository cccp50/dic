"""Token vocabulary and greedy decoders for GigaAM-v2 (CTC and RNN-T).

Vocabulary file (v2_vocab.txt) is plain text: one "token id" per line.
The space marker U+2581 maps to a real space; "<blk>" marks the blank.
"""

import numpy as np

SPACE_MARK = "\u2581"
BLANK_TOKEN = "<blk>"


def load_vocab(path) -> tuple[dict[int, str], int]:
    """Read vocabulary file -> (id -> token map, blank index)."""
    vocab: dict[int, str] = {}
    blank = 0
    with open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip("\n")
            if not line:
                continue
            token, _, idx = line.rpartition(" ")
            if not idx.isdigit():
                token, idx = line, ""
                continue
            vocab[int(idx)] = token.replace(SPACE_MARK, " ")
            if token == BLANK_TOKEN:
                blank = int(idx)
    return vocab, blank


def ids_to_text(ids: list[int], vocab: dict[int, str]) -> str:
    return "".join(vocab.get(int(i), "") for i in ids)


def ctc_greedy(log_probs: np.ndarray, blank: int, encoder_len: int | None = None) -> list[int]:
    """Argmax + collapse repeats + drop blanks.

    log_probs: [T, V] (already sliced to encoder length).
    """
    tokens = np.asarray(log_probs, dtype=np.float32).argmax(axis=-1)
    if encoder_len is not None:
        tokens = tokens[: int(encoder_len)]
    out: list[int] = []
    prev = -1
    for t in tokens:
        tok = int(t)
        if tok != prev and tok != blank:
            out.append(tok)
        prev = tok
    return out


class RnntGreedy:
    """Greedy RNN-T decoding against ONNX decoder and joint sessions.

    Keeps the prediction-network output cached: the decoder ONNX is only
    re-run when the emitted token actually changes, which mirrors the
    reference implementation and keeps CPU time low.
    """

    def __init__(self, decoder_session, joint_session, blank: int, max_tokens_per_step: int = 10):
        self._dec = decoder_session
        self._joint = joint_session
        self._blank = int(blank)
        self._max_tokens = int(max_tokens_per_step)
        self._dec_in = decoder_session.get_inputs()
        self._joint_in = joint_session.get_inputs()

    def _run_decoder(self, token: int, h: np.ndarray, c: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        inputs = list(self._dec_in)
        token_io = next((i for i in inputs if i.type == "tensor(int64)"), inputs[0])
        state_ios = [i for i in inputs if i is not token_io]
        outs = self._dec.run(
            None,
            {
                token_io.name: np.asarray([[token]], dtype=np.int64),
                state_ios[0].name: h,
                state_ios[1].name: c,
            },
        )
        # outputs: dec (prediction for the consumed token), then h, c
        dec_out, h_new, c_new = outs[0], outs[1], outs[2]
        return dec_out, h_new, c_new

    def _joint_logits(self, enc_frame: np.ndarray, dec_out: np.ndarray) -> np.ndarray:
        names = [i.name for i in self._joint_in]
        enc_name = next((n for n in names if n.lower().startswith("enc")), None)
        dec_name = next((n for n in names if n.lower().startswith("dec")), None)
        if not enc_name or not dec_name:
            a, b = self._joint_in
            if int(a.shape[-2]) >= int(b.shape[-2]):
                enc_name, dec_name = a.name, b.name
            else:
                enc_name, dec_name = b.name, a.name
        enc = enc_frame.reshape(1, -1, 1).astype(np.float32)
        dec = dec_out.transpose(0, 2, 1).astype(np.float32)
        (logits,) = self._joint.run(["joint"], {enc_name: enc, dec_name: dec})
        return np.squeeze(logits, axis=(0, 1, 2))

    def decode(self, encoded: np.ndarray, encoded_len: int) -> list[int]:
        """encoded: [T, D] float32; encoded_len: number of valid frames."""
        h = np.zeros((1, 1, 320), dtype=np.float32)
        c = np.zeros((1, 1, 320), dtype=np.float32)
        dec_out, _, _ = self._run_decoder(self._blank, h, c)

        tokens: list[int] = []
        limit_frames = int(encoded_len)
        token_cap = limit_frames * self._max_tokens
        t = 0
        emitted = 0
        while t < limit_frames and len(tokens) < token_cap:
            logits = self._joint_logits(encoded[t], dec_out)
            tok = int(np.argmax(logits))
            if tok == self._blank:
                t += 1
                emitted = 0
                continue
            tokens.append(tok)
            emitted += 1
            dec_out, h, c = self._run_decoder(tok, h, c)
            if emitted >= self._max_tokens:
                t += 1
                emitted = 0
        return tokens
