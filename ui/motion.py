"""Премиальные движения: появление, растворение, аккордеон, каретка.

Лёгкие пружинные кривые как в «Пиши»: cubic-bezier(.19, 1, .22, 1) —
быстрый выезд и мягкая остановка, как у лучших приложений macOS.
"""

from PyQt6.QtCore import (
    QEasingCurve,
    QObject,
    QParallelAnimationGroup,
    QPointF,
    QPropertyAnimation,
    QRect,
    QTimer,
    pyqtSignal,
)


def spring() -> QEasingCurve:
    """cubic-bezier(.19, 1, .22, 1) — выезд с пружинной остановкой."""
    curve = QEasingCurve(QEasingCurve.Type.BezierSpline)
    curve.addCubicBezierSegment(QPointF(0.19, 1.0), QPointF(0.22, 1.0), QPointF(1.0, 1.0))
    return curve


def settle() -> QEasingCurve:
    """cubic-bezier(.65, 0, .25, 1) — ровное перемещение."""
    curve = QEasingCurve(QEasingCurve.Type.BezierSpline)
    curve.addCubicBezierSegment(QPointF(0.65, 0.0), QPointF(0.25, 1.0), QPointF(1.0, 1.0))
    return curve


def _keep(widget: QObject, anim) -> None:
    """Анимации не должны собраться сборщиком мусора на ходу."""
    motions = getattr(widget, "_motions", None)
    if motions is None:
        motions = []
        widget._motions = motions  # type: ignore[attr-defined]
    motions[:] = [a for a in motions if a.state() != QPropertyAnimation.State.Stopped]
    motions.append(anim)


def _scaled(rect: QRect, k: float) -> QRect:
    dw, dh = int(rect.width() * (1 - k)), int(rect.height() * (1 - k))
    return rect.adjusted(dw // 2, dh // 2, -(dw - dw // 2), -(dh - dh // 2))


def appear(widget, ms: int = 240, scale: float = 0.965, opacity: bool = True) -> None:
    """Всплытие: лёгкий рост из центра с растворением."""
    target = widget.geometry()
    start = _scaled(target, scale)
    widget.setWindowOpacity(0.0)
    widget.setGeometry(start)
    widget.show()
    widget.raise_()
    group = QParallelAnimationGroup(widget)

    geo = QPropertyAnimation(widget, b"geometry", widget)
    geo.setDuration(ms)
    geo.setStartValue(start)
    geo.setEndValue(target)
    geo.setEasingCurve(spring())
    group.addAnimation(geo)

    if opacity:
        op = QPropertyAnimation(widget, b"windowOpacity", widget)
        op.setDuration(max(120, int(ms * 0.7)))
        op.setStartValue(0.0)
        op.setEndValue(1.0)
        op.setEasingCurve(QEasingCurve.Type.OutCubic)
        group.addAnimation(op)

    _keep(widget, group)
    group.start()


def dissolve(widget, ms: int = 200, scale: float = 0.98, on_done=None) -> None:
    """Растворение: уход в прозрачность с лёгким сжатием, затем hide."""
    if not widget.isVisible():
        if on_done:
            on_done()
        return
    target = widget.geometry()
    end = _scaled(target, scale)
    group = QParallelAnimationGroup(widget)

    op = QPropertyAnimation(widget, b"windowOpacity", widget)
    op.setDuration(ms)
    op.setStartValue(1.0)
    op.setEndValue(0.0)
    op.setEasingCurve(QEasingCurve.Type.InCubic)
    group.addAnimation(op)

    geo = QPropertyAnimation(widget, b"geometry", widget)
    geo.setDuration(ms)
    geo.setStartValue(target)
    geo.setEndValue(end)
    geo.setEasingCurve(QEasingCurve.Type.InCubic)
    group.addAnimation(geo)

    def _finish() -> None:
        widget.hide()
        widget.setWindowOpacity(1.0)
        if on_done:
            on_done()

    group.finished.connect(_finish)
    _keep(widget, group)
    group.start()


class Blinker(QObject):
    """Мягкое дыхание: ровный период, половина — видим."""

    flipped = pyqtSignal(bool)

    def __init__(self, parent: QObject | None = None, half_period_ms: int = 530):
        super().__init__(parent)
        self._on = True
        self._timer = QTimer(self)
        self._timer.setInterval(half_period_ms)
        self._timer.timeout.connect(self._tick)

    def _tick(self) -> None:
        self._on = not self._on
        self.flipped.emit(self._on)

    def start(self) -> None:
        self._on = True
        self.flipped.emit(True)
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self._on = True
        self.flipped.emit(True)

    @property
    def on(self) -> bool:
        return self._on


def toggle_slide(container, show: bool, ms: int = 240) -> None:
    """Аккордеон «Ещё»: рост высоты с растворением содержимого."""
    from PyQt6.QtWidgets import QGraphicsOpacityEffect

    if show:
        container.setVisible(True)
        container.setMaximumHeight(0)
        eff = container.graphicsEffect()
        if not isinstance(eff, QGraphicsOpacityEffect):
            eff = QGraphicsOpacityEffect(container)
            container.setGraphicsEffect(eff)
        eff.setOpacity(0.0)

        group = QParallelAnimationGroup(container)
        h = QPropertyAnimation(container, b"maximumHeight", container)
        h.setDuration(ms)
        h.setStartValue(0)
        h.setEndValue(max(1, container.sizeHint().height()))
        h.setEasingCurve(spring())
        o = QPropertyAnimation(eff, b"opacity", container)
        o.setDuration(max(140, int(ms * 0.8)))
        o.setStartValue(0.0)
        o.setEndValue(1.0)
        o.setEasingCurve(QEasingCurve.Type.OutCubic)
        group.addAnimation(h)
        group.addAnimation(o)

        def _open() -> None:
            container.setMaximumHeight(16777215)

        group.finished.connect(_open)
        _keep(container, group)
        group.start()
    else:
        group = QParallelAnimationGroup(container)
        h = QPropertyAnimation(container, b"maximumHeight", container)
        h.setDuration(int(ms * 0.8))
        h.setStartValue(container.height())
        h.setEndValue(0)
        h.setEasingCurve(QEasingCurve.Type.InCubic)
        group.addAnimation(h)
        eff = container.graphicsEffect()
        if isinstance(eff, QGraphicsOpacityEffect):
            o = QPropertyAnimation(eff, b"opacity", container)
            o.setDuration(int(ms * 0.8))
            o.setStartValue(eff.opacity())
            o.setEndValue(0.0)
            o.setEasingCurve(QEasingCurve.Type.InCubic)
            group.addAnimation(o)
        group.finished.connect(container.hide)
        _keep(container, group)
        group.start()