"""Загрузка модели: одна кнопка — самая качественная GigaAM.

Главный (запечатанный) процесс в сеть не ходит: по нажатию запускается
отдельный недолговечный процесс ``Dic.exe --download-model ...``, который
берёт фиксированный набор файлов с Hugging Face и пишет прогресс в
JSON-файл, который эта плашка опрашивает таймером.
"""

import json
import subprocess
import sys

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from dic import paths
from dic.downloader import BEST_VARIANT, best_label


def _human(n: int) -> str:
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} КБ"
    return f"{n / (1024 * 1024):.0f} МБ"


class ModelDownloadWidget(QWidget):
    downloaded = pyqtSignal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        row = QHBoxLayout()
        self.button = QPushButton("Скачать модель")
        self.button.setObjectName("primary")
        self.button.setToolTip(best_label())
        self.button.clicked.connect(self._start)
        row.addWidget(self.button)
        row.addStretch(1)
        layout.addLayout(row)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        self.bar.hide()
        layout.addWidget(self.bar)

        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self._proc: subprocess.Popen | None = None
        self._status_path = None
        self._timer = QTimer(self)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self._poll)

    # --- запуск ----------------------------------------------------------

    def _command(self, dest, status_path) -> list[str]:
        if getattr(sys, "frozen", False):
            return [sys.executable, "--download-model", str(dest), BEST_VARIANT, str(status_path)]
        return [
            sys.executable,
            str(paths.app_dir() / "dic.pyw"),
            "--download-model",
            str(dest),
            BEST_VARIANT,
            str(status_path),
        ]

    def _start(self) -> None:
        dest = paths.models_dir()
        self._status_path = dest / ".download-status.json"
        try:
            self._proc = subprocess.Popen(
                self._command(dest, self._status_path),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            self.status.setText(f"Не удалось запустить загрузку: {exc}")
            return
        self.button.setEnabled(False)
        self.bar.show()
        self.bar.setRange(0, 0)  # неопределённый, пока не пришёл первый кусок
        self.status.setText("Скачивание началось…")
        self._timer.start()

    # --- опрос -----------------------------------------------------------

    def _read_status(self) -> dict | None:
        try:
            return json.loads(self._status_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _poll(self) -> None:
        data = self._read_status()
        running = self._proc is not None and self._proc.poll() is None
        if data:
            state = data.get("state")
            if state == "downloading":
                total, done = int(data.get("total_bytes") or 0), int(data.get("done_bytes") or 0)
                idx, count = int(data.get("index") or 0), int(data.get("count") or 0)
                if total > 0:
                    self.bar.setRange(0, 100)
                    self.bar.setValue(min(100, done * 100 // total))
                    self.status.setText(f"{_human(done)} из {_human(total)} · файл {idx + 1} из {count}")
                else:
                    self.bar.setRange(0, 0)
                    self.status.setText(f"Файл {idx + 1} из {count}…")
            elif state == "skipped" and running:
                self.status.setText(f"Уже на месте: {data.get('file', '')}")
        if running:
            return
        # процесс завершился
        self._timer.stop()
        self.button.setEnabled(True)
        code = self._proc.returncode if self._proc else None
        self._proc = None
        if data and data.get("state") == "done":
            self.bar.setRange(0, 100)
            self.bar.setValue(100)
            self.status.setText("Готово. Диктование подхватит модель через пару секунд.")
            self.downloaded.emit()
        elif data and data.get("state") == "error":
            self.bar.hide()
            self.status.setText(
                f"Не получилось: {data.get('message', '')}. Проверьте сеть или положите файлы в models/ сами."
            )
        else:
            self.bar.hide()
            self.status.setText(f"Загрузка завершилась с кодом {code}. Файлы можно положить в models/ вручную.")


__all__ = ["ModelDownloadWidget", "best_label", "BEST_VARIANT"]