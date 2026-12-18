"""Текущая тема оформления: чтобы рисующим виджетам знать цвета.

Тему ставит style.build() — кто нарисовал окно, тот и выбрал цвета.
"""

from .palette import get

NAME = {"now": "dark"}


def use(theme: str) -> None:
    NAME["now"] = "light" if theme == "light" else "dark"


def current() -> str:
    return NAME["now"]


def colors() -> dict:
    return get(current())