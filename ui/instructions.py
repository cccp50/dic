"""Модели: одна кнопка — лучшая GigaAM; руками — по желанию."""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from dic import paths, version

from . import motion
from .download_widget import ModelDownloadWidget, best_label

MANUAL_TEXT = """\
<p>Приложение само качает самую качественную модель — {best} (около 940 МБ).
Кнопка выше кладёт её в папку <b>models</b> отдельным коротким процессом,
только с Hugging Face; сам Диктование в сеть не ходит никогда.</p>
<p>Хотите легче и быстрее — положите файлы в <b>models</b> сами из репозитория
<a href="{repo}">huggingface.co/istupakov/gigaam-v2-onnx</a>: словарь
<b>v2_vocab.txt</b> и модель — RNN-T точнее, CTC быстрее, версии int8 в разы
меньше полных. Достаточно любой одной.</p>
"""


class InstructionsDialog(QDialog):
    modelDownloaded = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Модель — Диктование")
        self.setMinimumSize(560, 480)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 18)
        root.setSpacing(14)

        title = QLabel("Модель")
        title.setObjectName("title")
        root.addWidget(title)
        sub = QLabel(f"{version.PRIVACY_LINE} Скачивание — только по вашей кнопке.")
        sub.setObjectName("sub")
        sub.setWordWrap(True)
        root.addWidget(sub)

        self.download_widget = ModelDownloadWidget()
        self.download_widget.downloaded.connect(self.modelDownloaded.emit)
        root.addWidget(self.download_widget)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        browser.setHtml(
            MANUAL_TEXT.format(best=best_label(), repo=version.MODEL_REPO_URL)
        )
        root.addWidget(browser, 1)

        url_row = QHBoxLayout()
        url_label = QLabel("Ссылка:")
        url_label.setObjectName("sub")
        self.url_field = QLabel(version.MODEL_REPO_URL)
        self.url_field.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        copy_btn = QPushButton("Скопировать")
        copy_btn.setObjectName("flat")
        copy_btn.clicked.connect(self._copy_url)
        url_row.addWidget(url_label)
        url_row.addWidget(self.url_field, 1)
        url_row.addWidget(copy_btn)
        root.addLayout(url_row)

        buttons = QHBoxLayout()
        open_models = QPushButton("Открыть папку моделей")
        open_models.setObjectName("flat")
        open_models.clicked.connect(self._open_models)
        close = QPushButton("Понятно")
        close.setObjectName("primary")
        close.clicked.connect(self.accept)
        buttons.addWidget(open_models)
        buttons.addStretch(1)
        buttons.addWidget(close)
        root.addLayout(buttons)

        motion.appear(self, ms=240, scale=0.98)

    def _copy_url(self) -> None:
        from PyQt6.QtWidgets import QApplication

        QApplication.clipboard().setText(self.url_field.text())

    @staticmethod
    def _open_models() -> None:
        import subprocess

        subprocess.Popen(["explorer", str(paths.models_dir())])