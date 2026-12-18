"""Light rule-based polish of recognised text. No extra models, no network."""

import re

_SPACE_RUN = re.compile(r"\s+")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.!?;:%])")
_SENTENCE_END = ".!?…"


def polish(text: str, capitalize: bool = True, final_period: bool = False) -> str:
    text = (text or "").strip()
    text = _SPACE_RUN.sub(" ", text)
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    if not text:
        return text
    if capitalize:
        for i, ch in enumerate(text):
            if ch.isalpha():
                text = text[:i] + ch.upper() + text[i + 1 :]
                break
    if final_period and text[-1].isalnum():
        text = text + "."
    return text
