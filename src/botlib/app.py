from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import Any

from telethon import TelegramClient, events
from telethon.sessions import StringSession

from .context import FlowContext
from .flow import Flow
from .screen import Screen
from .storage import MemoryStateStorage, StateStorage
from .state import ChatState


MenuHandler = Callable[[FlowContext], Awaitable[Screen | str | None]]
ActionHandler = Callable[[FlowContext], Awaitable[Any]]
MessageHandler = Callable[[FlowContext], Awaitable[Any]]


class BotApp:
    def __init__(
        self,
        api_id: int,
        api_hash: str,
        *,
        bot_token: str | None = None,
        session: str = "bot",
        session_string: str | None = None,
        storage: StateStorage | None = None,
        command_prefix: str = ".",
    ) -> None:
        self.bot_token = bot_token
        self.command_prefix = command_prefix
        if session_string:
            self.client = TelegramClient(StringSession(session_string), api_id, api_hash)
        else:
            self.client = TelegramClient(session, api_id, api_hash)

        self.storage = storage or MemoryStateStorage()
        self._menus: dict[str, MenuHandler] = {}
        self._actions: dict[str, ActionHandler] = {}
        self._action_patterns: list[tuple[re.Pattern[str], ActionHandler]] = []
        self._state_handlers: dict[str, MessageHandler] = {}
        self._commands: dict[str, MessageHandler] = {}
        self._user_commands: dict[str, MessageHandler] = {}
        self._flows: dict[str, Flow] = {}
        self._default_message_handler: MessageHandler | None = None
        self._chat_states: dict[tuple[int, int | None], ChatState] = {}

        self.client.add_event_handler(self._on_callback, events.CallbackQuery())
        self.client.add_event_handler(self._on_message, events.NewMessage(incoming=True))

    def menu(self, name: str):
        def decorator(func: MenuHandler) -> MenuHandler:
            self._menus[name] = func
            return func

        return decorator

    def action(self, value: str):
        def decorator(func: ActionHandler) -> ActionHandler:
            self._actions[value] = func
            return func

        return decorator

    def action_regex(self, pattern: str):
        compiled = re.compile(pattern)

        def decorator(func: ActionHandler) -> ActionHandler:
            self._action_patterns.append((compiled, func))
            return func

        return decorator

    def on_state(self, state: str):
        def decorator(func: MessageHandler) -> MessageHandler:
            self._state_handlers[state] = func
            return func

        return decorator

    def command(self, name: str):
        def decorator(func: MessageHandler) -> MessageHandler:
            self._commands[name] = func
            return func

        return decorator

    def on_message(self, func: MessageHandler) -> MessageHandler:
        self._default_message_handler = func
        return func

    def flow(self, name: str) -> Flow:
        flow = Flow(self, name)
        self._flows[name] = flow
        return flow

    def user_command(self, name: str):
        def decorator(func: MessageHandler) -> MessageHandler:
            self._user_commands[name] = func
            return func

        return decorator

    async def start(self) -> None:
        if self.bot_token:
            await self.client.start(bot_token=self.bot_token)
        else:
            await self.client.start()

    async def run(self) -> None:
        await self.start()
        await self.client.run_until_disconnected()

    async def get_chat_state(self, chat_id: int, user_id: int | None) -> ChatState:
        key = (chat_id, user_id)
        if key not in self._chat_states:
            self._chat_states[key] = await self.storage.load(chat_id, user_id) or ChatState()
        return self._chat_states[key]

    async def save_chat_state(self, chat_id: int, user_id: int | None) -> None:
        key = (chat_id, user_id)
        state = self._chat_states.get(key)
        if state is None:
            return
        if not state.message_id and not state.state and not state.active_menu and not state.data:
            await self.storage.delete(chat_id, user_id)
            self._chat_states.pop(key, None)
            return
        await self.storage.save(chat_id, user_id, state)

    async def _render_menu(
        self,
        ctx: FlowContext,
        name: str,
        *,
        reset_state: bool = True,
    ):
        renderer = self._menus[name]
        if reset_state:
            ctx.chat_state.state = None
        ctx.chat_state.active_menu = name
        result = await renderer(ctx)
        if result is None:
            return None
        return await ctx.show(result)

    async def _on_callback(self, event) -> None:
        chat_id = event.chat_id
        if chat_id is None:
            return

        user_id = getattr(event, "sender_id", None)
        ctx = FlowContext(self, event, chat_id, user_id, await self.get_chat_state(chat_id, user_id))
        data = (event.data or b"").decode("utf-8", errors="ignore")

        if data.startswith("menu:"):
            await self._render_menu(ctx, data.split(":", 1)[1])
            await self.save_chat_state(chat_id, user_id)
            return

        handler = self._actions.get(data)
        if handler is not None:
            await handler(ctx)
            await self.save_chat_state(chat_id, user_id)
            return

        for pattern, pattern_handler in self._action_patterns:
            match = pattern.fullmatch(data)
            if match:
                ctx.update(regex=match)
                await pattern_handler(ctx)
                await self.save_chat_state(chat_id, user_id)
                return

        await ctx.answer("No handler for this button", alert=True)

    async def _on_message(self, event) -> None:
        if not getattr(event, "raw_text", None):
            return

        chat_id = event.chat_id
        if chat_id is None:
            return

        if getattr(event, "via_bot_id", None):
            return

        user_id = getattr(event, "sender_id", None)
        ctx = FlowContext(self, event, chat_id, user_id, await self.get_chat_state(chat_id, user_id))
        text = event.raw_text.strip()
        command = text.split()[0].lstrip("/")

        if text.startswith("/") and command in self._commands:
            await self._commands[command](ctx)
            await self.save_chat_state(chat_id, user_id)
            return

        prefix_command = self._extract_user_command(text)
        if prefix_command and prefix_command in self._user_commands:
            await self._user_commands[prefix_command](ctx)
            await self.save_chat_state(chat_id, user_id)
            return

        if await self._try_handle_flow(ctx):
            await self.save_chat_state(chat_id, user_id)
            return

        if ctx.state and ctx.state in self._state_handlers:
            await self._state_handlers[ctx.state](ctx)
            await self.save_chat_state(chat_id, user_id)
            return

        if self._default_message_handler is not None:
            await self._default_message_handler(ctx)
            await self.save_chat_state(chat_id, user_id)

    def _extract_user_command(self, text: str) -> str | None:
        if not self.command_prefix:
            return None
        if not text.startswith(self.command_prefix):
            return None
        return text.split()[0][len(self.command_prefix) :]

    async def _try_handle_flow(self, ctx: FlowContext) -> bool:
        state = ctx.state or ""
        if not state.startswith("__flow__:"):
            return False
        flow_name = ctx.data.get("_flow_name")
        if not flow_name:
            return False
        flow = self._flows.get(flow_name)
        if flow is None:
            return False
        return await flow.handle(ctx)
