"""Быстрый визуальный прогон интерфейса: панель, плашка, значки.

    QT_QPA_PLATFORM=offscreen python tools/render_shots.py
"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

OUT = Path(os.environ.get("DIC_SHOTS", r"C:\tmp\ui_shots"))
OUT.mkdir(parents=True, exist_ok=True)


def settle(app, ms=400):
    end = time.monotonic() + ms / 1000.0
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.016)


def main() -> None:
    from PyQt6.QtGui import QFont, QFontDatabase
    from PyQt6.QtWidgets import QApplication

    from dic import config, paths
    from ui import icons, style
    from ui.about import AboutDialog
    from ui.overlay import Overlay
    from ui.settings_panel import SettingsPanel

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    for font in sorted((paths.assets_dir() / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(font))
    app.setFont(QFont("Golos Text", 10))

    for theme in ("dark", "light"):
        app.setStyleSheet(style.build(theme))
        panel = SettingsPanel(config.load(), "ready", "GigaAM-v2 RNN-T (fp32)")
        panel.show()
        settle(app, 350)
        panel.grab().save(str(OUT / f"panel_{theme}.png"))
        panel.key_btn.click()
        settle(app, 250)
        if panel._popup is not None:
            panel._popup.grab().save(str(OUT / f"choice_{theme}.png"))
            panel._popup.close()
        panel.close()

        panel = SettingsPanel(config.load(), "missing", "")
        panel.show()
        settle(app, 300)
        panel.grab().save(str(OUT / f"panel_missing_{theme}.png"))
        panel.close()

        ov = Overlay(theme)
        for state, fn in (("rec", ov.show_recording), ("proc", ov.show_processing)):
            fn()
            settle(app, 320)
            ov.grab().save(str(OUT / f"overlay_{state}_{theme}.png"))

        for i in range(20):
            ov.set_level(0.15 + 0.8 * abs(__import__("math").sin(i / 3.0)))
        ov.show_typing("Проверка голосового набора")
        settle(app, 120)
        ov.grab().save(str(OUT / f"overlay_typing_{theme}.png"))
        settle(app, 1500)
        ov.grab().save(str(OUT / f"overlay_done_{theme}.png"))

        ov.show_notice("Модель не найдена: скачайте модель в панели")
        settle(app, 360)
        ov.grab().save(str(OUT / f"overlay_notice_{theme}.png"))
        ov.close()

    app.setStyleSheet(style.build("dark"))
    about = AboutDialog()
    about.resize(540, 460)
    about.show()
    settle(app, 400)
    about.grab().save(str(OUT / "about.png"))

    for state in ("idle", "rec", "proc", "missing"):
        icons.tray_icon(state, "dark").pixmap(64, 64).save(str(OUT / f"tray_{state}.png"))
    icons.app_icon(128).pixmap(128, 128).save(str(OUT / "app_icon.png"))

    print("saved to", OUT)


if __name__ == "__main__":
    main()