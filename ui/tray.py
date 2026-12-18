"""Значок в трее: одно нажатие любой кнопкой открывает панель настроек."""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QSystemTrayIcon

from . import icons


class Tray(QSystemTrayIcon):
    settingsRequested = pyqtSignal()

    def __init__(self, theme: str = "dark"):
        super().__init__(icons.tray_icon("idle", theme))
        self.theme = theme
        self._state = "idle"
        self.setToolTip("Диктование")
        self.activated.connect(self._on_activated)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        # Двойной клик не учитываем: Windows сначала шлёт Trigger, потом
        # DoubleClick — иначе панель успела бы открыться и сразу закрыться.
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.Context,
        ):
            self.settingsRequested.emit()

    # --- состояние ------------------------------------------------------------

    def set_state(self, state: str) -> None:
        self._state = state
        self.setIcon(icons.tray_icon(state, self.theme))
        titles = {
            "idle": "Диктование",
            "rec": "Диктование — запись",
            "proc": "Диктование — распознавание",
            "missing": "Диктование — модели нет",
        }
        self.setToolTip(titles.get(state, "Диктование"))

    def apply_theme(self, theme: str) -> None:
        self.theme = theme
        self.set_state(self._state)
