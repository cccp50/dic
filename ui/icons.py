"""Значки приложения: ретро-микрофон и его состояния в трее.

Картинка микрофона лежит в assets/icons/dic.png (её собирает
tools/make_icon.py из большой исходной PNG). Состояния трея — та же
картинка с цветным значком в углу. Если картинки почему-то нет,
значки рисуются кодом, как раньше — приложение не сломается.
"""

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from dic import paths

from .palette import get

TRAY_SIZES = (16, 24, 32, 48, 64)


# --- микрофон из картинки -------------------------------------------------------


def _mic_pixmap(edge: int) -> QPixmap | None:
    """Квадрат edge×edge с микрофоном по центру."""
    source = paths.assets_dir() / "icons" / "dic.png"
    if not source.is_file():
        return None
    pm = QPixmap(str(source))
    if pm.isNull():
        return None
    return pm.scaled(edge, edge, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


def app_icon(size: int = 128, theme: str = "dark") -> QIcon:
    """Значок приложения и всех окон — микрофон."""
    icon = QIcon()
    for edge in TRAY_SIZES:
        pm = _mic_pixmap(edge)
        if pm is not None and not pm.isNull():
            icon.addPixmap(pm)
    if icon.isNull():
        return _drawn_app_icon(size, theme)
    return icon


def tray_icon(state: str = "idle", theme: str = "dark") -> QIcon:
    """state: idle | rec | proc | missing."""
    icon = QIcon()
    for edge in TRAY_SIZES:
        pm = _mic_pixmap(edge)
        if pm is None or pm.isNull():
            continue
        _badge(pm, state, theme)
        icon.addPixmap(pm)
    if icon.isNull():
        return _drawn_tray_icon(state, theme)
    return icon


def _badge(pm: QPixmap, state: str, theme: str) -> None:
    """Цветной кружок в правом углу — понимать состояние без подписей."""
    c = get(theme)
    edge = pm.width()
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    r = edge * 0.15
    cx, cy = edge - r * 0.95, edge - r * 0.95

    if state == "rec":
        fill = c["danger"]
    elif state == "proc":
        fill = c["accent"]
    else:
        fill = c["danger"]

    # ободок, чтобы кружок читался на любой панели задач
    ring = QColor(18, 17, 16) if theme != "light" else QColor(28, 26, 22)
    p.setPen(QPen(ring, max(1.0, edge * 0.03), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(QBrush(QColor(fill)))
    p.drawEllipse(QPointF(cx, cy), r, r)

    p.setPen(QPen(QColor(c["paper"]), max(1.0, edge * 0.04), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if state == "proc":
        # золотая дуга — «думаю»
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(cx - r * 0.62, cy - r * 0.62, r * 1.24, r * 1.24), 40 * 16, 260 * 16)
    elif state == "missing":
        p.drawLine(QPointF(cx - r * 0.55, cy - r * 0.55), QPointF(cx + r * 0.55, cy + r * 0.55))
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(c["paper"])))
        p.drawEllipse(QPointF(cx, cy), r * 0.32, r * 0.32)
    p.end()


def mic_glyph(size: int = 96, theme: str = "dark") -> QPixmap:
    """Микрофон крупным планом — для окон."""
    pm = _mic_pixmap(size)
    if pm is not None and not pm.isNull():
        return pm
    return _drawn_mic_glyph(size, theme)


# --- рисование (запасной вариант) ----------------------------------------------


def _painter(px: int) -> tuple[QPainter, QPixmap]:
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    return p, pm


def _sheet_path(p: QPainter, rect: QRectF, fold: float) -> None:
    path = QPainterPath()
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    path.moveTo(x, y)
    path.lineTo(x + w - fold, y)
    path.lineTo(x + w, y + fold)
    path.lineTo(x + w, y + h)
    path.lineTo(x, y + h)
    path.closeSubpath()
    p.drawPath(path)


def _drawn_app_icon(size: int, theme: str) -> QIcon:
    """Старый значок: скруглённый стол, лист, золотая печать."""
    c = get(theme)
    p, pm = _painter(size)
    radius = size * 0.22
    p.setPen(QPen(QColor(c["accent"]), max(1.0, size / 128)))
    p.setBrush(QBrush(QColor(c["desk"])))
    p.drawRoundedRect(QRectF(size * 0.05, size * 0.05, size * 0.9, size * 0.9), radius, radius)
    sheet = QRectF(size * 0.26, size * 0.18, size * 0.46, size * 0.64)
    p.setBrush(QBrush(QColor(c["paper"])))
    p.setPen(QPen(QColor(c["accent_print"]), max(1.0, size / 128)))
    _sheet_path(p, sheet, size * 0.12)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(c["ink3"])))
    for i, frac in enumerate((0.24, 0.38, 0.52, 0.66)):
        p.drawRoundedRect(
            QRectF(
                sheet.x() + sheet.width() * 0.14,
                sheet.y() + sheet.height() * frac,
                sheet.width() * (0.72 if i != 3 else 0.45),
                size * 0.04,
            ),
            size * 0.02,
            size * 0.02,
        )
    p.setBrush(QBrush(QColor(c["accent"])))
    p.drawEllipse(QRectF(sheet.x() + sheet.width() * 0.14, sheet.y() + sheet.height() * 0.76, size * 0.1, size * 0.1))
    p.end()
    return QIcon(pm)


def _drawn_tray_icon(state: str, theme: str) -> QIcon:
    c = get(theme)
    size = 64
    p, pm = _painter(size)
    p.setPen(QPen(QColor(c["accent"]), size / 42, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(QBrush(QColor(c["desk"])))
    p.drawRoundedRect(QRectF(size * 0.08, size * 0.08, size * 0.84, size * 0.84), size * 0.2, size * 0.2)
    if state == "idle":
        p.setPen(QPen(QColor(c["ink"]), size / 22, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(size * 0.41, size * 0.24, size * 0.18, size * 0.32), size * 0.09, size * 0.09)
        p.drawLine(QPointF(size * 0.32, size * 0.5), QPointF(size * 0.68, size * 0.5))
        p.drawLine(QPointF(size * 0.5, size * 0.56), QPointF(size * 0.5, size * 0.66))
        p.drawArc(QRectF(size * 0.36, size * 0.55, size * 0.28, size * 0.24), -180 * 16, 180 * 16)
    elif state == "rec":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(c["danger"])))
        p.drawEllipse(QRectF(size * 0.26, size * 0.26, size * 0.48, size * 0.48))
        p.setBrush(QBrush(QColor(c["paper"])))
        p.drawEllipse(QRectF(size * 0.43, size * 0.43, size * 0.14, size * 0.14))
    elif state == "proc":
        p.setPen(QPen(QColor(c["accent"]), size / 13, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(size * 0.27, size * 0.27, size * 0.46, size * 0.46), 40 * 16, 260 * 16)
    else:
        p.setPen(QPen(QColor(c["danger"]), size / 13, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(size * 0.5, size * 0.5), size * 0.23, size * 0.23)
        p.drawLine(QPointF(size * 0.38, size * 0.38), QPointF(size * 0.62, size * 0.62))
    p.end()
    return QIcon(pm)


def _drawn_mic_glyph(size: int, theme: str) -> QPixmap:
    c = get(theme)
    p, pm = _painter(size)
    color = QColor(c["accent"])
    p.setPen(QPen(color, size / 11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(QBrush(color))
    p.drawRoundedRect(QRectF(size * 0.37, size * 0.17, size * 0.26, size * 0.4), size * 0.13, size * 0.13)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(size * 0.25, size * 0.31, size * 0.5, size * 0.48), -180 * 16, 180 * 16)
    p.drawLine(QPointF(size * 0.5, size * 0.79), QPointF(size * 0.5, size * 0.91))
    p.drawLine(QPointF(size * 0.33, size * 0.91), QPointF(size * 0.67, size * 0.91))
    p.end()
    return pm


__all__ = ["app_icon", "tray_icon", "mic_glyph"]