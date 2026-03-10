from __future__ import annotations

from dataclasses import dataclass, field

from .buttons import ButtonSpec


@dataclass(slots=True)
class Screen:
    text: str
    buttons: list[list[ButtonSpec]] = field(default_factory=list)
    parse_mode: str = "html"
    link_preview: bool = False
