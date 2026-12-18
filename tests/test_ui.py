"""Offscreen UI render: панель настроек, оверлей, иконки.

Run: QT_QPA_PLATFORM=offscreen python tests/test_ui.py
Saves PNGs to /tmp/ui_shots for visual inspection.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtGui import QFont, QFontDatabase  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from dic import config, paths  # noqa: E402

OUT = Path("/tmp/ui_shots")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    for font in sorted((paths.assets_dir() / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(font))
    app.setFont(QFont("Golos Text", 10))

    from ui import icons, style  # noqa: E402
    from ui.about import AboutDialog  # noqa: E402
    from ui.overlay import Overlay  # noqa: E402
    from ui.settings_panel import SettingsPanel  # noqa: E402

    import numpy as np  # noqa: E402

    for theme in ("dark", "light"):
        app.setStyleSheet(style.build(theme))

        panel = SettingsPanel(config.load(), "ready", "GigaAM-v2 RNN-T (int8)")
        panel.show()
        for _ in range(25):
            app.processEvents()
        panel.grab().save(str(OUT / f"panel_{theme}.png"))
        panel.key_btn.click()
        for _ in range(10):
            app.processEvents()
        if panel._popup is not None:
            panel._popup.grab().save(str(OUT / f"choice_{theme}.png"))
            panel._popup.close()
        panel.close()

        ov = Overlay(theme)
        ov.show_recording()
        for i in range(26):
            ov.set_level(0.2 + 0.8 * abs(np.sin(i / 3.0)))
        ov._update_time()
        ov._seconds = 3.75
        ov.text.setText("3.7 с · говорите…")
        ov.grab().save(str(OUT / f"overlay_rec_{theme}.png"))

        ov.show_typing("Проверка голосового набора")
        ov.grab().save(str(OUT / f"overlay_result_{theme}.png"))
        ov._fade_out()

    app.setStyleSheet(style.build("dark"))
    panel = SettingsPanel(config.load(), "missing", "")
    panel.show()
    for _ in range(25):
        app.processEvents()
    panel.grab().save(str(OUT / "panel_missing.png"))
    panel.close()

    about = AboutDialog()
    about.resize(540, 460)
    about.grab().save(str(OUT / "about.png"))

    for state in ("idle", "rec", "proc", "missing"):
        icon = icons.tray_icon(state, "dark")
        icon.pixmap(64, 64).save(str(OUT / f"tray_{state}.png"))
    icons.app_icon(128).pixmap(128, 128).save(str(OUT / "app_icon.png"))

    print("saved to", OUT)
    QTimer.singleShot(50, app.quit)
    app.exec()


if __name__ == "__main__":
    main()
