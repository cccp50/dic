"""Панель настроек в стиле «Ещё» из «Пиши».

Обычный текст — включено, зачёркнутый — выключено. Выбор из нескольких
вариантов открывается окошком над пунктом; выбранный вариант подчёркнут.
Всё по умолчанию выключено, настройки применяются при закрытии панели.
"""

from PyQt6.QtCore import QPoint, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from dic import audio, version

from . import theme
from .download_widget import ModelDownloadWidget

KEY_CHOICES = (
    ("rctrl", "Правый контроль"),
    ("lctrl", "Левый контроль"),
    ("capslock", "Caps Lock"),
    ("rshift", "Правый шифт"),
    ("ralt", "Правый альт"),
    ("pause", "Пауза"),
    ("scrolllock", "Scroll Lock"),
    ("f9", "F9"),
    ("none", "Не назначено"),
)


class TextButton(QPushButton):
    """Пункт без рамки: включено — текст, выключено — зачёркнутый текст."""

    def __init__(self, text: str, on: bool = True, underline: bool = False, parent=None):
        super().__init__(text, parent)
        self.on = on
        self.underline = underline
        self.setObjectName("tg")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event) -> None:
        colors = theme.colors()
        if self.underMouse():
            color = colors["ink_hi"]
        else:
            color = colors["ink2"] if self.on else colors["ink3"]

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(color), 1))

        fm = self.fontMetrics()
        baseline = (self.height() - fm.height()) // 2 + fm.ascent()
        p.drawText(0, baseline, self.text())
        width = fm.horizontalAdvance(self.text())

        if not self.on:
            # линия идёт через середину букв, а не по их нижнему краю
            y = baseline - max(3, int(fm.ascent() * 0.52))
            p.drawLine(QPoint(0, y), QPoint(width, y))
        if self.underline:
            y = baseline + max(2, fm.descent() // 2)
            p.drawLine(QPoint(0, y), QPoint(width, y))
        p.end()

    def set_state(self, on: bool, underline: bool = False) -> None:
        self.on = on
        self.underline = underline
        self.update()


class ChoicePopup(QFrame):
    """Небольшое окошко с вариантами над пунктом."""

    picked = pyqtSignal(object)

    def __init__(self, choices, current, parent=None):
        super().__init__(None, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("choices")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 9, 11, 9)
        layout.setSpacing(2)
        for value, label in choices:
            item = TextButton(label, on=True, underline=value == current)
            item.setObjectName("choice")
            item.clicked.connect(lambda _checked=False, v=value: self._pick(v))
            layout.addWidget(item)

    def _pick(self, value) -> None:
        self.picked.emit(value)
        self.close()

    def show_above(self, button: QWidget) -> None:
        self.adjustSize()
        pos = button.mapToGlobal(QPoint(0, 0))
        self.move(pos.x(), pos.y() - self.height() - 6)
        self.show()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class SettingsPanel(QWidget):
    settingsApplied = pyqtSignal(dict)
    themePreview = pyqtSignal(str)
    modelDownloaded = pyqtSignal()
    exitRequested = pyqtSignal()
    aboutRequested = pyqtSignal()
    closeRequested = pyqtSignal()

    def __init__(self, cfg: dict, model_state: str, model_label: str, parent=None):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("panel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(780, 300)

        self.cfg = dict(cfg)
        self._model_state = model_state
        self._model_label = model_label
        self._popup: ChoicePopup | None = None
        self._downloading = False

        # скрытый загрузчик: сам качает модель, мы показываем прогресс в пункте
        self._downloader = ModelDownloadWidget(self)
        self._downloader.hide()
        self._downloader.downloaded.connect(self._model_done)
        self._dl_timer = QTimer(self)
        self._dl_timer.setInterval(400)
        self._dl_timer.timeout.connect(self._poll_download)

        root = QHBoxLayout(self)
        root.setContentsMargins(38, 24, 38, 22)
        root.setSpacing(48)

        col1 = self._column("РАБОТА")
        col2 = self._column("ТЕКСТ И ВИД")
        col3 = self._column("СИСТЕМА")
        root.addLayout(col1, 1)
        root.addLayout(col2, 1)
        root.addLayout(col3, 1)

        self._build_key(col1)
        self._build_mic(col1)
        self._build_model(col1)
        col1.addStretch(1)
        self._build_text(col2)
        self._build_look(col2)
        col2.addStretch(1)
        self._build_system(col3)
        self._build_links(col3)

    # --- каркас ---------------------------------------------------------------

    @staticmethod
    def _column(title: str) -> QVBoxLayout:
        box = QVBoxLayout()
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(9)
        head = QLabel(title)
        head.setObjectName("section")
        box.addWidget(head)
        box.addSpacing(9)
        return box

    @staticmethod
    def _value(label: str, underlined: bool = True) -> QLabel:
        note = QLabel(label)
        note.setObjectName("value")
        if underlined:
            font = note.font()
            font.setUnderline(True)
            note.setFont(font)
        return note

    def _row(self, col: QVBoxLayout, button: TextButton, value: QLabel | None = None) -> QWidget:
        wrap = QWidget()
        h = QHBoxLayout(wrap)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(12)
        h.addWidget(button, 1)
        if value is not None:
            h.addWidget(value, 0, Qt.AlignmentFlag.AlignRight)
        col.addWidget(wrap)
        return wrap

    # --- пункты ---------------------------------------------------------------

    def _build_key(self, col: QVBoxLayout) -> None:
        current = self.cfg.get("ptt_key", "rctrl")
        self.key_btn = TextButton("Диктовка")
        self._row(col, self.key_btn, None)
        self.key_btn.clicked.connect(lambda: self._open_choice(self.key_btn, KEY_CHOICES, self.cfg.get("ptt_key", "rctrl"), self._pick_key))

    def _pick_key(self, value) -> None:
        self.cfg["ptt_key"] = value

    def _build_mic(self, col: QVBoxLayout) -> None:
        self._mic_choices = self._mic_list()
        self.mic_btn = TextButton("Микрофон")
        self._row(col, self.mic_btn, None)
        self.mic_btn.clicked.connect(lambda: self._open_choice(self.mic_btn, self._mic_choices, int(self.cfg.get("mic_device", -1)), self._pick_mic))

    def _pick_mic(self, value) -> None:
        self.cfg["mic_device"] = value

    def _build_model(self, col: QVBoxLayout) -> None:
        ready = self._model_state == "ready"
        self.model_btn = TextButton("Модель", on=ready)
        self.model_value = self._value(self._model_label if ready else "нет", underlined=False)
        self._row(col, self.model_btn, self.model_value)
        self.model_btn.clicked.connect(self._on_model)

    @staticmethod
    def _mic_list() -> tuple:
        choices = [(-1, "Системный микрофон")]
        for dev in audio.list_devices():
            name = dev["name"] + (" · по умолчанию" if dev.get("default") else "")
            choices.append((dev["index"], name))
        return tuple(choices)

    def _pick_mic(self, value) -> None:
        self.cfg["mic_device"] = value
        self.mic_value.setText(next((name for v, name in self._mic_choices if v == value), "Системный микрофон"))

    def _build_text(self, col: QVBoxLayout) -> None:
        self.cap = TextButton("Заглавная", on=bool(self.cfg.get("capitalize", False)))
        self.period = TextButton("Точка", on=bool(self.cfg.get("final_period", False)))
        col.addWidget(self.cap)
        col.addWidget(self.period)
        self.cap.clicked.connect(lambda: self._toggle_bool("capitalize", self.cap))
        self.period.clicked.connect(lambda: self._toggle_bool("final_period", self.period))

    def _build_look(self, col: QVBoxLayout) -> None:
        light = self.cfg.get("theme", "dark") == "light"
        self.light = TextButton("Светлая", on=light)
        self.bubbles = TextButton("Пузыри", on=bool(self.cfg.get("overlay", False)))
        col.addWidget(self.light)
        col.addWidget(self.bubbles)
        self.light.clicked.connect(self._toggle_theme)
        self.bubbles.clicked.connect(lambda: self._toggle_bool("overlay", self.bubbles))

    def _build_system(self, col: QVBoxLayout) -> None:
        self.sounds = TextButton("Звуки", on=bool(self.cfg.get("sounds", False)))
        self.autostart = TextButton("Автозапуск", on=bool(self.cfg.get("autostart", False)))
        col.addWidget(self.sounds)
        col.addWidget(self.autostart)
        self.sounds.clicked.connect(lambda: self._toggle_bool("sounds", self.sounds))
        self.autostart.clicked.connect(lambda: self._toggle_bool("autostart", self.autostart))

    def _build_links(self, col: QVBoxLayout) -> None:
        col.addStretch(1)
        about = TextButton("О программе", on=True)
        about.setObjectName("link")
        about.clicked.connect(self.aboutRequested.emit)
        quit_button = TextButton("Выход", on=True)
        quit_button.setObjectName("link")
        quit_button.clicked.connect(self.exitRequested.emit)
        col.addWidget(about)
        col.addWidget(quit_button)
        close_button = TextButton("Закрыть панель", on=True)
        close_button.setObjectName("link")
        close_button.clicked.connect(self.closeRequested.emit)
        col.addWidget(close_button)
        note = QLabel(f"Диктование {version.VERSION}")
        note.setObjectName("dim")
        col.addWidget(note)

    # --- поведение ------------------------------------------------------------

    def _toggle_bool(self, key: str, button: TextButton) -> None:
        value = not self.cfg.get(key, False)
        self.cfg[key] = value
        button.set_state(value)

    def _toggle_theme(self) -> None:
        value = not self.cfg.get("theme", "dark") == "light"
        self.cfg["theme"] = "light" if value else "dark"
        self.light.set_state(value)
        self.themePreview.emit(self.cfg["theme"])

    def _open_choice(self, button: TextButton, choices, current, on_pick) -> None:
        if self._popup is not None and self._popup.isVisible():
            self._popup.close()
        popup = ChoicePopup(choices, current)
        popup.picked.connect(on_pick)
        popup.show_above(button)
        self._popup = popup

    def _on_model(self) -> None:
        if self._model_state == "ready" or self._downloading:
            return
        self._downloading = True
        self.model_value.setText("скачивание…")
        self._downloader._start()
        self._dl_timer.start()

    def _poll_download(self) -> None:
        data = self._downloader._read_status()
        if not data or data.get("state") != "downloading":
            return
        total = int(data.get("total_bytes") or 0)
        done = int(data.get("done_bytes") or 0)
        if total:
            self.model_value.setText(f"{min(99, done * 100 // total)}%")

    def _model_done(self) -> None:
        self._dl_timer.stop()
        self._downloading = False
        self._model_state = "ready"
        self._model_label = "GigaAM-v2"
        self.model_btn.set_state(True)
        self.model_value.setText(self._model_label)
        self.modelDownloaded.emit()

    def set_model_state(self, state: str, label: str) -> None:
        if self._downloading:
            return
        self._model_state = state
        self._model_label = label
        ready = state == "ready"
        self.model_btn.set_state(ready)
        self.model_value.setText(label or ("нет" if not ready else "GigaAM-v2"))

    # --- показ и закрытие -----------------------------------------------------

    def show_panel(self) -> None:
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.center().x() - self.width() // 2, screen.bottom() - self.height() - 28)
        self.show()
        self.raise_()
        self.activateWindow()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        from dic.log import log

        log("ui:", "панель закрыта")
        if self._popup is not None:
            self._popup.close()
        self.settingsApplied.emit(dict(self.cfg))
        super().closeEvent(event)
