"""Сборка значков приложения из исходной картинки.

Берёт большую PNG с микрофоном (лежит в корне проекта) и делает из неё:

    assets/icons/dic.png   — картинка для самого приложения (256×256)
    assets/icons/dic.ico   — файл значка для exe и папки (16…256)

Запуск:  python tools/make_icon.py
"""

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtGui import QImage, QPainter  # noqa: E402

SOURCE = ROOT / "app-icon-of-a-vintage-1950s-broadcast-microphone--.png"
ICONS_DIR = ROOT / "assets" / "icons"
OUT_PNG = ICONS_DIR / "dic.png"
OUT_ICO = ICONS_DIR / "dic.ico"

SIZES = (16, 24, 32, 48, 64, 128, 256)
PADDING = 0.06  # воздух вокруг микрофона


def load_source() -> QImage:
    img = QImage(str(SOURCE))
    if img.isNull():
        raise SystemExit(f"не удалось открыть исходную картинку: {SOURCE}")
    return img.convertToFormat(QImage.Format.Format_ARGB32)


def content_box(img: QImage) -> tuple[int, int, int, int]:
    """Границы непрозрачной части: (x, y, w, h)."""
    w, h = img.width(), img.height()
    step = 2
    left, top, right, bottom = w, h, 0, 0
    for y in range(0, h, step):
        for x in range(0, w, step):
            if img.pixelColor(x, y).alpha() > 8:
                if x < left:
                    left = x
                if x > right:
                    right = x
                if y < top:
                    top = y
                if y > bottom:
                    bottom = y
    if right <= left or bottom <= top:
        return 0, 0, w, h
    return left, top, right - left + 1, bottom - top + 1


def render(size: int, box: tuple[int, int, int, int], src: QImage) -> QImage:
    """Квадрат нужного размера с микрофоном по центру."""
    x, y, w, h = box
    canvas = QImage(size, size, QImage.Format.Format_ARGB32)
    canvas.fill(Qt.GlobalColor.transparent)

    inner = size * (1.0 - 2 * PADDING)
    scale = min(inner / w, inner / h)
    dw, dh = max(1, round(w * scale)), max(1, round(h * scale))
    dx, dy = (size - dw) // 2, (size - dh) // 2

    piece = src.copy(x, y, w, h)
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    p.drawImage(dx, dy, piece.scaled(dw, dh, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
    p.end()
    return canvas


def png_bytes(img: QImage) -> bytes:
    from PyQt6.QtCore import QBuffer, QIODevice

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def write_ico(entries: list[tuple[int, bytes]]) -> None:
    """ICO с картинками в формате PNG (так делает Windows с Vista)."""
    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    directory = b""
    for size, data in entries:
        edge = 0 if size >= 256 else size
        directory += struct.pack("<BBBBHHII", edge, edge, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    OUT_ICO.write_bytes(header + directory + b"".join(data for _, data in entries))


def main() -> int:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    src = load_source()
    box = content_box(src)
    print(f"исходник {src.width()}x{src.height()}, микрофон в рамке {box}")

    big = render(256, box, src)
    big.save(str(OUT_PNG), "PNG")
    print(f"записан {OUT_PNG.relative_to(ROOT)}")

    entries = [(size, png_bytes(render(size, box, src))) for size in SIZES]
    write_ico(entries)
    print(f"записан {OUT_ICO.relative_to(ROOT)} ({len(entries)} размеров)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
