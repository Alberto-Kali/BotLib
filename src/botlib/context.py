from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from telethon import Button
from telethon.errors import MessageNotModifiedError
from telethon.tl.custom.message import Message

from .buttons import ButtonSpec
from .screen import Screen
from .state import ChatState


@dataclass(slots=True)
class FlowContext:
    app: Any
    event: Any
    chat_id: int
    user_id: int | None
    chat_state: ChatState

    @property
    def data(self) -> dict[str, Any]:
        return self.chat_state.data

    @property
    def state(self) -> str | None:
        return self.chat_state.state

    @property
    def flow_data(self) -> dict[str, Any]:
        return self.chat_state.data.setdefault("_flow_data", {})

    async def answer(self, text: str, *, alert: bool = False) -> None:
        if hasattr(self.event, "answer"):
            await self.event.answer(text, alert=alert)

    async def send(self, text: str, *, buttons=None, parse_mode: str = "html") -> Message:
        return await self.app.client.send_message(
            self.chat_id,
            text,
            buttons=self._build_buttons(buttons or []),
            parse_mode=parse_mode,
            link_preview=False,
        )

    async def show(
        self,
        screen: Screen | str,
        *,
        buttons=None,
        parse_mode: str = "html",
        replace: bool = True,
    ) -> Message:
        if isinstance(screen, str):
            screen = Screen(text=screen, buttons=buttons or [], parse_mode=parse_mode)

        if replace:
            current = await self._resolve_current_message()
            if current is not None:
                try:
                    edited = await current.edit(
                        screen.text,
                        buttons=self._build_buttons(screen.buttons),
                        parse_mode=screen.parse_mode,
                        link_preview=screen.link_preview,
                    )
                    self.chat_state.message_id = edited.id
                    return edited
                except MessageNotModifiedError:
                    return current
                except Exception:
                    pass

        message = await self.app.client.send_message(
            self.chat_id,
            screen.text,
            buttons=self._build_buttons(screen.buttons),
            parse_mode=screen.parse_mode,
            link_preview=screen.link_preview,
        )
        self.chat_state.message_id = message.id
        return message

    async def open_menu(self, name: str, *, reset_state: bool = True) -> Message:
        return await self.app._render_menu(self, name, reset_state=reset_state)

    def set_state(self, value: str | None) -> None:
        self.chat_state.state = value

    def update(self, **kwargs: Any) -> None:
        self.chat_state.data.update(kwargs)

    async def reset(self, *, drop_screen: bool = False) -> None:
        if drop_screen:
            await self.clear_screen()
        self.chat_state.message_id = None
        self.chat_state.state = None
        self.chat_state.active_menu = None
        self.chat_state.data.clear()

    async def clear_screen(self) -> None:
        current = await self._resolve_current_message()
        if current is None:
            return
        try:
            await current.delete()
        finally:
            self.chat_state.message_id = None

    async def _resolve_current_message(self) -> Message | None:
        if self.chat_state.message_id is not None:
            try:
                return await self.app.client.get_messages(self.chat_id, ids=self.chat_state.message_id)
            except Exception:
                self.chat_state.message_id = None

        if hasattr(self.event, "get_message"):
            try:
                message = await self.event.get_message()
                if message:
                    self.chat_state.message_id = message.id
                    return message
            except Exception:
                return None

        return None

    @staticmethod
    def _build_buttons(rows: list[list[ButtonSpec]]):
        built: list[list[Any]] = []
        for row in rows:
            built_row = []
            for item in row:
                if item.url:
                    built_row.append(Button.url(item.text, item.url))
                elif item.data:
                    built_row.append(Button.inline(item.text, item.data.encode("utf-8")))
            if built_row:
                built.append(built_row)
        return built or None
