from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ChatState:
    message_id: int | None = None
    state: str | None = None
    active_menu: str | None = None
    data: dict[str, Any] = field(default_factory=dict)
