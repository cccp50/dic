"""Плашка записи: стеклянная пилюля у нижнего края экрана.

Состояния: слушаю (пульсирующая точка, волны голоса, счётчик),
распознавание (золотой вихрь), печать (текст вырастает посимвольно
с кареткой), извещение. Движения — пружинные, как в «Пиши».
"""

import math
from collections import deque

from PyQt6.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QApplication,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QWidget,
)

from . import motion
from .palette import get

REC_MS = 40          # пульс точки
LEVEL_MS = 30        # сглаживание волн
SWIRL_MS = 16        # вихрь распознавания
REVEAL_MS = 13       # скорость "печати" на плашке
HOLD_MS = 1100       # пауза после полного текста
NOTICE_MS = 3200

MAX_CHARS = 130


class PulseDot(QWidget):
    """Мягкое дыхание точки: запись идёт."""

    def __init__(self, theme: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.theme = theme
        self._alpha = 1.0
        self._phase = 0.0
        self.setFixedSize(10, 10)
        self._timer = QTimer(self)
        self._timer.setInterval(REC_MS)
        self._timer.timeout.connect(self._tick)

    def _tick(self) -> None:
        self._phase += REC_MS / 1000.0 * 2.6
        self._alpha = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(self._phase))
        self.update()

    def start(self) -> None:
        self._phase = 0.0
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self._alpha = 1.0
        self.update()

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        c = get(self.theme)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        col = QColor(c["danger"])
        col.setAlphaF(self._alpha * 0.9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawEllipse(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))
        p.end()


class LevelBars(QWidget):
    """Волны голоса: тонкие золотые столбики, плавно догоняют уровень."""

    def __init__(self, theme: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.theme = theme
        self._levels: deque[float] = deque(maxlen=28)
        self._target = 0.06
        self._smooth = 0.06
        self.setFixedSize(132, 20)
        self._timer = QTimer(self)
        self._timer.setInterval(LEVEL_MS)
        self._timer.timeout.connect(self._tick)

    def push(self, level: float) -> None:
        self._target = max(0.05, min(1.0, level))

    def clear(self) -> None:
        self._levels.clear()
        self._target = 0.05
        self._smooth = 0.05
        self.update()

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self.clear()

    def _tick(self) -> None:
        self._smooth += (self._target - self._smooth) * 0.30
        self._levels.append(self._smooth)
        self.update()

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        c = get(self.theme)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        accent = QColor(c["accent"])
        base = QColor(c["hair2"])
        w, h = self.width(), self.height()
        n = 28
        step = w / n
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(n):
            lvl = self._levels[i] if i < len(self._levels) else 0.05
            bar_h = max(3.0, lvl * (h - 4))
            x = int(i * step)
            p.setBrush(base if lvl <= 0.09 else accent)
            p.drawRoundedRect(
                QRectF(x + step * 0.22, (h - bar_h) / 2, max(2.0, step * 0.56), bar_h), 1.5, 1.5
            )
        p.end()


class Swirl(QWidget):
    """Золотой вихрь: модель думает."""

    def __init__(self, theme: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.theme = theme
        self._angle = 0
        self.setFixedSize(20, 20)
        self._timer = QTimer(self)
        self._timer.setInterval(SWIRL_MS)
        self._timer.timeout.connect(self._tick)

    def _tick(self) -> None:
        self._angle = (self._angle + 24) % 360
        self.update()

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self.update()

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        c = get(self.theme)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy, r = self.width() / 2, self.height() / 2, 7.5
        p.setPen(QPen(QColor(c["hair2"]), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        p.setPen(QPen(QColor(c["accent"]), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(cx - r, cy - r, r * 2, r * 2), self._angle * 16, 110 * 16)
        p.drawArc(QRectF(cx - r, cy - r, r * 2, r * 2), (self._angle + 180) * 16, 40 * 16)
        p.end()


class Caret(QWidget):
    """Каретка: золотая черта, которая дышит."""

    def __init__(self, theme: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.theme = theme
        self._blink = motion.Blinker(self)
        self._blink.flipped.connect(self._apply)
        self.setFixedSize(2, 18)

    def _apply(self, on: bool) -> None:
        self.setVisible(on)
        self.update()

    def start(self) -> None:
        self._blink.start()

    def stop(self) -> None:
        self._blink.stop()
        self.setVisible(True)

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        c = get(self.theme)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c["accent"]))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 1, 1)
        p.end()


class Overlay(QWidget):
    """Плашка: слушаю → распознавание → печать посимвольно."""

    clicked = pyqtSignal(str)

    def __init__(self, theme: str = "dark"):
        super().__init__(None)
        self.theme = theme
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._shadow = QGraphicsDropShadowEffect(self)
        self.setGraphicsEffect(self._shadow)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.setSpacing(10)

        self.dot = PulseDot(theme)
        self.bars = LevelBars(theme)
        self.timer_lab = QLabel()
        self.timer_lab.setFont(QFont("Golos Text", 12))
        self.swirl = Swirl(theme)
        self.proc_lab = QLabel("распознавание")
        self.proc_lab.setFont(QFont("Golos Text", 13))
        self.text = QLabel()
        self.text.setFont(QFont("Literata", 15))
        self.text.setWordWrap(True)
        self.text.setMaximumWidth(560)
        self.text.setMaximumHeight(44)
        self.caret = Caret(theme)
        self.notice_lab = QLabel()
        self.notice_lab.setFont(QFont("Golos Text", 13))
        self.notice_lab.setWordWrap(True)
        self.notice_lab.setMaximumWidth(560)

        typing_box = QHBoxLayout()
        typing_box.setSpacing(4)
        typing_box.setContentsMargins(0, 0, 0, 0)
        typing_box.addWidget(self.text)
        typing_box.addWidget(self.caret, 0, Qt.AlignmentFlag.AlignTop)

        for w in (
            self.dot,
            self.bars,
            self.timer_lab,
            self.swirl,
            self.proc_lab,
            self.notice_lab,
        ):
            layout.addWidget(w, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(typing_box, 0)

        self._mode = "hidden"
        self._seconds = 0.0
        self._full = ""
        self._reveal_pos = 0

        self._tick = QTimer(self)
        self._tick.setInterval(250)
        self._tick.timeout.connect(self._update_time)
        self._reveal = QTimer(self)
        self._reveal.setInterval(REVEAL_MS)
        self._reveal.timeout.connect(self._reveal_step)
        self._hold = QTimer(self)
        self._hold.setSingleShot(True)
        self._hold.timeout.connect(self._fade_out)

        self.apply_theme(theme)
        self.setMinimumHeight(40)

    # --- оформление ----------------------------------------------------------

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        for w in (self.dot, self.bars, self.swirl, self.caret):
            w.apply_theme(theme)
        self._shadow.setColor(QColor(get(theme)["shadow"]))
        self._shadow.setBlurRadius(38)
        self._shadow.setOffset(0, 10)
        self.dot.update()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        c = get(self.theme)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setBrush(QColor(c["glass"]))
        p.setPen(QPen(QColor(c["hair2"]), 1.0))
        radius = min(22.0, self.height() / 2)
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), radius, radius)
        p.end()

    def _mode_widgets(self, mode: str) -> None:
        mapping = {
            "rec": (self.dot, self.bars, self.timer_lab),
            "proc": (self.swirl, self.proc_lab),
            "typing": (self.text, self.caret),
            "notice": (self.notice_lab,),
        }
        shown = set(mapping.get(mode, ()))
        for w in (
            self.dot,
            self.bars,
            self.timer_lab,
            self.swirl,
            self.proc_lab,
            self.text,
            self.caret,
            self.notice_lab,
        ):
            w.setVisible(w in shown)

    # --- состояния -------------------------------------------------------------

    def _place(self, animate: bool = True) -> None:
        self.adjustSize()
        if self.width() < 120:
            self.resize(120, self.height())
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = geo.x() + (geo.width() - self.width()) // 2
        y = geo.y() + geo.height() - self.height() - 64
        self.setGeometry(x, y, self.width(), self.height())
        if animate:
            motion.appear(self, ms=240)

    def show_recording(self) -> None:
        self._reveal.stop()
        self._hold.stop()
        self._tick.stop()
        self.dot.stop()
        self.bars.stop()
        self.swirl.stop()
        self.caret.stop()
        self._mode = "rec"
        self.dot.start()
        self.bars.clear()
        self.bars.start()
        self.timer_lab.setText("0:00")
        self._seconds = 0.0
        self._mode_widgets("rec")
        self._tick.start(250)
        self._place()

    def show_processing(self) -> None:
        self._reveal.stop()
        self._hold.stop()
        self._tick.stop()
        self.dot.stop()
        self.bars.stop()
        self.caret.stop()
        self._mode = "proc"
        self.swirl.start()
        self._mode_widgets("proc")
        self._place()

    def show_typing(self, text: str) -> None:
        """Текст вырастает посимвольно, каретка дышит — как живая печать."""
        self._reveal.stop()
        self._hold.stop()
        self._tick.stop()
        self.dot.stop()
        self.bars.stop()
        self.swirl.stop()
        self._mode = "typing"
        self._full = text if len(text) <= MAX_CHARS else text[: MAX_CHARS - 1] + "…"
        self._reveal_pos = 0
        self.text.setText("")
        self.caret.stop()
        self.caret.setVisible(True)
        self._mode_widgets("typing")
        self._place()
        self._reveal.start()

    def show_notice(self, text: str, ms: int = NOTICE_MS) -> None:
        self._reveal.stop()
        self._hold.stop()
        self._tick.stop()
        self.dot.stop()
        self.bars.stop()
        self.swirl.stop()
        self.caret.stop()
        self._mode = "notice"
        short = text if len(text) <= 110 else text[:107] + "…"
        self.notice_lab.setText(short)
        self._mode_widgets("notice")
        self._place()
        self._hold.start(ms)

    def hide_soon(self, ms: int = 260) -> None:
        self._hold.start(ms)

    def _fade_out(self) -> None:
        self._mode = "hidden"
        self.dot.stop()
        self.bars.stop()
        self.swirl.stop()
        self.caret.stop()
        self._reveal.stop()
        self._tick.stop()
        motion.dissolve(self, ms=200)

    # --- печать на плашке --------------------------------------------------------

    def _reveal_step(self) -> None:
        if self._mode != "typing":
            return
        step = 2 if len(self._full) > 48 else 1
        self._reveal_pos = min(len(self._full), self._reveal_pos + step)
        self.text.setText(self._full[: self._reveal_pos])
        if len(self._full[: self._reveal_pos]) < len(self._full):
            self._place(animate=False)
            return
        self._place(animate=False)
        self._reveal.stop()
        self.caret.start()
        self._hold.start(HOLD_MS)

    # --- служебное -----------------------------------------------------------------

    def _update_time(self) -> None:
        if self._mode != "rec":
            return
        self._seconds += 0.25
        secs = int(self._seconds)
        self.timer_lab.setText(f"{secs // 60}:{secs % 60:02d}")

    def set_level(self, level: float) -> None:
        if self._mode == "rec":
            self.bars.push(level)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.clicked.emit(self._mode)