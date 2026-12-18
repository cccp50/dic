"""Dic - Dictovanie. Entry point.

Run from source:  pythonw dic.pyw   (or `python dic.pyw`)
Frozen build:     Dic.exe

Everything happens offline: network is sealed before any library loads.
"""

import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

# Model-download subprocess entry: runs WITHOUT the netlock, in its own
# short-lived process, and touches only the fixed model files above.
# The sealed main process below is never given network access.
if sys.argv[1:2] == ["--download-model"]:
    from dic.downloader import main_cli

    sys.exit(main_cli(sys.argv[2:]))

from dic import netlock  # noqa: E402

netlock.install()  # seal the network before anything else imports

from dic import config, paths, singleinstance, version  # noqa: E402
from dic.log import log  # noqa: E402


def load_fonts(app) -> None:
    from PyQt6.QtGui import QFontDatabase

    fonts = sorted((paths.assets_dir() / "fonts").glob("*.ttf"))
    for font in fonts:
        QFontDatabase.addApplicationFont(str(font))


def main() -> int:
    if not singleinstance.acquire():
        log("main:", "второй запуск не открывает второе окно; выходим")
        return 0

    import traceback

    from PyQt6.QtGui import QFont
    from PyQt6.QtWidgets import QApplication, QSystemTrayIcon

    # PyQt6 при неперехваченном исключении в обработчикеQt завершает процесс.
    # Пишем ошибку в журнал и оставляем приложение рабочим.
    def _excepthook(kind, value, tb) -> None:
        log("ошибка:", "".join(traceback.format_exception(kind, value, tb)))

    sys.excepthook = _excepthook

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # трей — не окно: закрытие панели не выходит из программы
    app.setApplicationName(version.APP_NAME_ASCII)
    app.setApplicationDisplayName(version.APP_NAME)
    app.setStyle("Fusion")
    load_fonts(app)
    app.setFont(QFont("Golos Text", 10))

    cfg = config.load()
    theme = cfg.get("theme", "dark")

    def apply_theme(new_theme: str) -> None:
        nonlocal theme
        theme = new_theme
        from ui import style

        app.setStyleSheet(style.build(theme))

    apply_theme(theme)

    from dic import autostart
    from dic.engine import Engine
    from ui.about import AboutDialog
    from ui.icons import app_icon
    from ui.overlay import Overlay
    from ui.settings_panel import SettingsPanel
    from ui.tray import Tray

    app.setWindowIcon(app_icon(128, theme))

    engine = Engine()
    overlay = Overlay(theme)
    tray = Tray(theme)
    if not engine.cfg.get("overlay", False):
        overlay.hide()

    panel = None

    def apply_panel_settings(new_cfg: dict) -> None:
        new_theme = new_cfg.get("theme", "dark")
        if new_theme != theme:
            apply_theme(new_theme)
        engine.apply_settings(new_cfg)
        overlay.apply_theme(new_theme)
        if not new_cfg.get("overlay", False):
            overlay.hide()
        else:
            # если включили пузыри — убеждаемся, что оверлей не спрятан навсегда
            overlay.show()
            overlay.hide_soon(0)
        tray.apply_theme(new_theme)
        try:
            autostart.set_enabled(bool(new_cfg.get("autostart", False)))
        except Exception:
            pass

    def open_settings() -> None:
        nonlocal panel
        if panel is not None and panel.isVisible():
            panel.close()  # повторное нажатие по трею закрывает панель
            return
        label = engine._asr.info.label if (engine._asr and engine._asr_state == "ready") else ""
        if panel is None:
            panel = SettingsPanel(engine.cfg, engine.asr_state, label)
            panel.themePreview.connect(apply_theme)
            panel.modelDownloaded.connect(engine.reload_model)
            panel.settingsApplied.connect(apply_panel_settings)
            panel.aboutRequested.connect(lambda: AboutDialog().exec())
            panel.exitRequested.connect(shutdown)
            panel.closeRequested.connect(panel.close)
        else:
            panel.cfg = dict(engine.cfg)
            panel.set_model_state(engine.asr_state, label)
        log("ui:", "панель открыта")
        panel.show_panel()

    def on_notice(title: str, text: str) -> None:
        if engine.cfg.get("overlay", False):
            line = f"{title}: {text}" if text and len(text) < 90 else (text or title)
            overlay.show_notice(line, 3400)

    def on_model_state(state: str) -> None:
        tray.set_state("missing" if state == "missing" else "idle")

    def on_result(text: str) -> None:
        if engine.cfg.get("overlay", False):
            overlay.show_typing(text)

    engine.stateChanged.connect(tray.set_state)
    engine.notice.connect(on_notice)
    engine.modelStateChanged.connect(on_model_state)
    engine.levelChanged.connect(overlay.set_level)
    engine.resultReady.connect(on_result)

    tray.settingsRequested.connect(open_settings)
    overlay.clicked.connect(lambda mode: engine.stop() if mode == "rec" else overlay.hide())

    def on_state(state: str) -> None:
        if not engine.cfg.get("overlay", False):
            overlay.hide()
            return
        if state == "rec":
            overlay.show_recording()
        elif state == "proc":
            overlay.show_processing()
        elif state == "idle":
            overlay.hide_soon(400)

    def shutdown() -> None:
        log("main:", "запрошен выход")
        if panel is not None:
            panel.close()
        engine.shutdown()
        tray.hide()
        app.quit()

    engine.stateChanged.connect(on_state)
    tray.set_state("idle")

    if not QSystemTrayIcon.isSystemTrayAvailable():
        log("main:", "системный трей недоступен")
    tray.show()

    log("main:", "Диктование запущена, тема:", theme)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
