"""Стили приложения: бумажные тона «Пиши», Literata/Golos Text, золотая печать.

Все элементы одного радиуса (8) и одного при наведении: закругления
подчёркивают форму, ничего квадратного на скруглённых кнопках нет.
"""

from . import theme as theme_holder
from .palette import get

QSS_TEMPLATE = """
QWidget {{
    background: transparent;
    color: {ink};
    font-family: 'Golos Text', 'Segoe UI', system-ui;
    font-size: 13px;
}}
QMainWindow, QDialog {{
    background: {desk};
}}
QLabel {{ background: transparent; }}
QLabel#title {{
    font-family: 'Yeseva One', 'Literata', serif;
    font-size: 24px;
    color: {ink_hi};
}}
QLabel#sub {{
    color: {ink2};
    font-size: 12px;
}}
QLabel#section {{
    color: {ink2};
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1px;
}}
QLabel#dim {{ color: {ink3}; font-size: 12px; }}
QLabel#hint {{ color: {ink2}; font-size: 12px; }}
QLabel#warn {{ color: {danger}; }}
QLabel#value {{ color: {ink3}; font-size: 12px; }}

/* панель настроек: стекло, столбцы, текст вместо кнопок */
QWidget#panel {{
    background: {glass_hi};
    border: 1px solid {hair2};
    border-radius: 14px;
}}
QFrame#choices {{
    background: {glass_hi};
    border: 1px solid {hair2};
    border-radius: 10px;
}}
QPushButton#tg, QPushButton#choice, QPushButton#link {{
    background: transparent;
    border: none;
    outline: none;
    padding: 0;
    color: {ink2};
    font-size: 14px;
    text-align: left;
}}
QPushButton#link {{ font-size: 12.5px; color: {ink3}; }}

QFrame#card {{
    background: {card};
    border: 1px solid {hair};
    border-radius: 12px;
}}

QPushButton {{
    background: {field};
    border: 1px solid {hair2};
    border-radius: 8px;
    padding: 7px 16px;
    color: {ink};
    min-height: 20px;
}}
QPushButton:hover {{ background: {card_hi}; color: {ink_hi}; border-color: {ink3}; }}
QPushButton:pressed {{ background: {hair}; }}
QPushButton:focus {{ border-color: {accent}; }}
QPushButton:disabled {{ color: {ink3}; border-color: {hair}; }}
QPushButton#primary {{
    background: {accent};
    border: 1px solid {accent};
    color: {on_accent};
    font-weight: 600;
    border-radius: 8px;
    padding: 7px 22px;
}}
QPushButton#primary:hover {{ background: {accent_hi}; border-color: {accent_hi}; }}
QPushButton#primary:pressed {{ background: {accent_print}; }}
QPushButton#flat {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    color: {ink2};
    text-align: left;
    padding: 6px 10px;
    font-weight: 500;
}}
QPushButton#flat:hover {{ color: {ink_hi}; background: {card_hi}; border-color: {hair}; }}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {field};
    border: 1px solid {hair2};
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: {mark};
    min-height: 22px;
    color: {ink};
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover {{ border-color: {ink3}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {accent}; }}
QComboBox {{ padding-right: 26px; }}
QComboBox QAbstractItemView {{
    background: {glass_hi};
    border: 1px solid {hair2};
    border-radius: 10px;
    outline: none;
    padding: 5px;
    color: {ink};
    selection-background-color: {mark};
}}
QComboBox QAbstractItemView::item {{
    padding: 6px 10px;
    min-height: 20px;
    border-radius: 7px;
    background: transparent;
}}
QComboBox QAbstractItemView::item:hover {{ background: {card_hi}; color: {ink_hi}; }}
QComboBox QAbstractItemView::item:selected {{ background: {mark}; color: {ink_hi}; }}
QSpinBox::up-button, QSpinBox::down-button {{
    width: 18px;
    border: none;
    background: transparent;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {card_hi}; border-radius: 6px; }}

QCheckBox {{ spacing: 9px; padding: 3px 0px; }}
QCheckBox::indicator {{
    width: 18px; height: 18px;
    border: 1px solid {hair2};
    border-radius: 5px;
    background: {field};
}}
QCheckBox::indicator:hover {{ border-color: {ink3}; }}
QCheckBox::indicator:checked {{
    background: {accent};
    border-color: {accent};
}}
QCheckBox::indicator:checked:hover {{ background: {accent_hi}; }}

QRadioButton {{ spacing: 8px; }}
QRadioButton::indicator {{
    width: 16px; height: 16px;
    border: 1px solid {hair2};
    border-radius: 8px;
    background: {field};
}}
QRadioButton::indicator:checked {{
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.6, fx:0.5, fy:0.5,
        stop:0 {accent}, stop:0.55 {accent}, stop:0.7 {field}, stop:1 {field});
    border-color: {accent};
}}

QSlider::groove:horizontal {{
    height: 4px;
    background: {hair2};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 14px; height: 14px;
    margin: -6px 0;
    border-radius: 7px;
    background: {accent};
}}
QSlider::sub-page:horizontal {{ background: {mark}; border-radius: 2px; }}

QScrollBar:vertical {{
    background: transparent; width: 8px; margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {hair2}; border-radius: 4px; min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{ background: {ink3}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QProgressBar {{
    background: {hair};
    border: none;
    border-radius: 3px;
    color: {ink2};
}}
QProgressBar::chunk {{
    background: {accent};
    border-radius: 3px;
}}

QToolTip {{
    background: {glass_hi};
    color: {ink_hi};
    border: 1px solid {hair2};
    padding: 5px 9px;
    border-radius: 8px;
}}

QMenu {{
    background: {glass_hi};
    border: 1px solid {hair2};
    border-radius: 12px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 26px 7px 14px;
    border-radius: 8px;
    color: {ink};
}}
QMenu::item:selected {{ background: {card_hi}; color: {ink_hi}; }}
QMenu::item:disabled {{ color: {ink3}; }}
QMenu::separator {{ height: 1px; background: {hair}; margin: 5px 8px; }}

QListWidget {{
    background: {field};
    border: 1px solid {hair};
    border-radius: 10px;
    padding: 4px;
}}
QListWidget::item {{ padding: 4px 6px; border-radius: 6px; }}
QListWidget::item:hover {{ background: {card_hi}; }}
QListWidget::item:selected {{ background: {mark}; color: {ink_hi}; }}

QTextEdit, QPlainTextEdit, QTextBrowser {{
    background: {field};
    border: 1px solid {hair};
    border-radius: 10px;
    padding: 10px;
    selection-background-color: {mark};
}}

/* плашка записи */
QLabel#ov_text {{ color: {ink2}; background: transparent; }}
"""


def build(theme: str = "dark") -> str:
    name = theme if theme in ("dark", "light") else "dark"
    theme_holder.use(name)
    return QSS_TEMPLATE.format(**get(name))