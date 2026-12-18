"""Paper-tone palette, taken from the sibling Write app (assets/site.css).

Тот же бумажный стол: тёплый темный стол, чернила, золотая печать.
"""

DARK = {
    "desk": "#121110",
    "paper": "#faf8f0",
    "ink": "#d8d2c6",
    "ink_hi": "#f3eee3",
    "ink2": "#8f897e",
    "ink2b": "#b7b0a4",
    "ink3": "#5d5850",
    "accent": "#c8a66a",
    "accent_print": "#84672f",
    "accent_hi": "#e6d2a6",
    "danger": "#c97a6a",
    "bordeaux": "#c0667b",
    "hair": "rgba(216, 210, 198, 0.10)",
    "hair2": "rgba(216, 210, 198, 0.22)",
    "field": "rgba(216, 210, 198, 0.07)",
    "card": "rgba(216, 210, 198, 0.035)",
    "card_hi": "rgba(216, 210, 198, 0.07)",
    "glass": "rgba(18, 17, 16, 0.86)",
    "glass_hi": "rgba(18, 17, 16, 0.94)",
    "mark": "rgba(200, 166, 106, 0.26)",
    "on_accent": "#121110",
    "shadow": "rgba(0, 0, 0, 0.55)",
    "veil": "rgba(18, 17, 16, 0.60)",
    "ring_from": "#b8945b",
    "ring_to": "#e6d2a6",
}

LIGHT = {
    "desk": "#e5dece",
    "paper": "#fcf9f1",
    "ink": "#4a4338",
    "ink_hi": "#211d16",
    "ink2": "#6e6657",
    "ink2b": "#544d40",
    "ink3": "#9d9585",
    "accent": "#8a6a2c",
    "accent_print": "#6e5522",
    "accent_hi": "#b08c46",
    "danger": "#b04a39",
    "bordeaux": "#8d2f4c",
    "hair": "rgba(80, 62, 30, 0.10)",
    "hair2": "rgba(80, 62, 30, 0.22)",
    "field": "rgba(80, 62, 30, 0.06)",
    "card": "rgba(255, 255, 255, 0.42)",
    "card_hi": "rgba(255, 255, 255, 0.72)",
    "glass": "rgba(236, 230, 216, 0.92)",
    "glass_hi": "rgba(243, 238, 226, 0.96)",
    "mark": "rgba(160, 125, 55, 0.24)",
    "on_accent": "#fcf9f1",
    "shadow": "rgba(80, 62, 30, 0.30)",
    "veil": "rgba(120, 104, 76, 0.38)",
    "ring_from": "#9c7b3f",
    "ring_to": "#cfb47d",
}


def get(theme: str) -> dict:
    return DARK if theme != "light" else LIGHT