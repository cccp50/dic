"""About dialog: identity, privacy, blocked network attempts, credits."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout

from dic import netlock, version
from dic.config import DEFAULTS

from . import motion

CREDITS = """\
<p><b>{name}</b> - агент голосового набора: держишь клавишу, говоришь -
текст печатается в любом окне. Родственник «Пиши» (Write).</p>
<p>{privacy} Сеть заблокирована наглухо, прямо в коде: любая попытка
открыть соединение гасится. С момента запуска перехвачено попыток:
<b>{blocked}</b>.</p>
<p>Модель распознавания: <b>GigaAM-v2</b> (Сбер, лицензия MIT),
работает здесь же, на процессоре, через onnxruntime. Активность голоса:
<b>Silero VAD</b> (MIT). Шрифты: Literata, Golos Text, Yeseva One
(OFL Google Fonts). Всё остальное - Python и PyQt6.</p>
<p>Благодарность и сотрудничество: <a href="https://t.me/vnvax">@vnvax</a></p>
"""


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("О программе - Диктование")
        self.setMinimumSize(520, 430)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 16)
        root.setSpacing(10)

        title = QLabel(version.APP_NAME)
        title.setObjectName("title")
        root.addWidget(title)
        tagline = QLabel(version.TAGLINE)
        tagline.setObjectName("sub")
        root.addWidget(tagline)

        body = QTextBrowser()
        body.setOpenExternalLinks(True)
        body.setHtml(
            CREDITS.format(
                name=version.APP_NAME,
                privacy=version.PRIVACY_LINE,
                blocked=netlock.blocked_attempts(),
            )
        )
        root.addWidget(body, 1)

        buttons = QHBoxLayout()
        note = QLabel(f"Версия {version.VERSION}")
        note.setObjectName("sub")
        buttons.addWidget(note, 1)
        close = QPushButton("Понятно")
        close.setObjectName("primary")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        root.addLayout(buttons)

        motion.appear(self, ms=220, scale=0.98)
