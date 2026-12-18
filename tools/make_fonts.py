"""Cut static font instances from variable Google Fonts (OFL-licensed).

Run once at build time: python tools/make_fonts.py
Produces static TTFs with fixed weights that render identically on any
Windows/Qt version (variable-font weight handling is unreliable in Qt).
Sources are pre-downloaded from github.com/google/fonts (OFL).
"""
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

TMP = Path("/tmp/fonts")
OUT = Path(__file__).resolve().parent.parent / "assets" / "fonts"

JOBS = [
    # (source file, family name, [(wght, style suffix)])
    ("Literata-var.ttf", "Literata", [(400, "Regular"), (500, "Medium"), (600, "SemiBold"), (700, "Bold")]),
    ("GolosText-var.ttf", "Golos Text", [(400, "Regular"), (500, "Medium"), (600, "SemiBold"), (700, "Bold")]),
]


def instance(src: Path, family: str, wght: int, style: str, dst: Path) -> None:
    font = TTFont(str(src))
    axes = {a.axisTag: a for a in font["fvar"].axes}
    limits = {"wght": wght}
    for tag in axes:
        limits.setdefault(tag, axes[tag].defaultValue)
    # Name the family manually below; STAT tables of these fonts lack
    # AxisValues for arbitrary opsz points, so automatic renaming fails.
    font = instantiateVariableFont(font, limits, inplace=False, updateFontNames=False)
    # Keep the family name stable so Qt matches it; weight lives in OS/2.usWeightClass.
    name = font["name"]
    for nid, value in (
        (1, family),
        (2, style),
        (4, f"{family} {style}"),
        (6, f"{family.replace(' ', '')}-{style}"),
        (16, family),
        (17, style),
    ):
        name.setName(value, nid, 3, 1, 0x409)
        name.setName(value, nid, 1, 0, 0)
    font["OS/2"].usWeightClass = wght
    font.save(str(dst))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for src_name, family, weights in JOBS:
        src = TMP / src_name
        if not src.exists():
            raise SystemExit(f"missing source font: {src}")
        for wght, style in weights:
            dst = OUT / f"{family.replace(' ', '')}-{style}.ttf"
            instance(src, family, wght, style, dst)
            print("wrote", dst.name, dst.stat().st_size)
    # Yeseva One is already a static single-weight font.
    (OUT / "YesevaOne-Regular.ttf").write_bytes((TMP / "YesevaOne-Regular.ttf").read_bytes())
    print("wrote YesevaOne-Regular.ttf")


if __name__ == "__main__":
    main()
