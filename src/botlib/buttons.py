from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(slots=True, frozen=True)
class ButtonSpec:
    text: str
    data: str | None = None
    url: str | None = None


def button(text: str, data: str) -> ButtonSpec:
    return ButtonSpec(text=text, data=data)


def menu_button(text: str, menu_name: str) -> ButtonSpec:
    return ButtonSpec(text=text, data=f"menu:{menu_name}")


def url_button(text: str, url: str) -> ButtonSpec:
    return ButtonSpec(text=text, url=url)


def keyboard(*rows: Iterable[ButtonSpec]) -> list[list[ButtonSpec]]:
    return [list(row) for row in rows]
