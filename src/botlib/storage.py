from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path

from .state import ChatState


class StateStorage(ABC):
    @abstractmethod
    async def load(self, chat_id: int, user_id: int | None) -> ChatState | None:
        raise NotImplementedError

    @abstractmethod
    async def save(self, chat_id: int, user_id: int | None, state: ChatState) -> None:
        raise NotImplementedError

    @abstractmethod
    async def delete(self, chat_id: int, user_id: int | None) -> None:
        raise NotImplementedError


class MemoryStateStorage(StateStorage):
    def __init__(self) -> None:
        self._items: dict[tuple[int, int | None], ChatState] = {}

    async def load(self, chat_id: int, user_id: int | None) -> ChatState | None:
        return self._items.get((chat_id, user_id))

    async def save(self, chat_id: int, user_id: int | None, state: ChatState) -> None:
        self._items[(chat_id, user_id)] = ChatState(
            message_id=state.message_id,
            state=state.state,
            active_menu=state.active_menu,
            data=dict(state.data),
        )

    async def delete(self, chat_id: int, user_id: int | None) -> None:
        self._items.pop((chat_id, user_id), None)


class SQLiteStateStorage(StateStorage):
    def __init__(self, path: str | Path = "botlib-state.sqlite3") -> None:
        self.path = Path(path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _init_db(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_state (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    message_id INTEGER,
                    state TEXT,
                    active_menu TEXT,
                    data_json TEXT NOT NULL,
                    PRIMARY KEY (chat_id, user_id)
                )
                """
            )

    @staticmethod
    def _key_user_id(user_id: int | None) -> int:
        return user_id if user_id is not None else 0

    async def load(self, chat_id: int, user_id: int | None) -> ChatState | None:
        db_user_id = self._key_user_id(user_id)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT message_id, state, active_menu, data_json
                FROM chat_state
                WHERE chat_id = ? AND user_id = ?
                """,
                (chat_id, db_user_id),
            ).fetchone()

        if row is None:
            return None

        message_id, state, active_menu, data_json = row
        return ChatState(
            message_id=message_id,
            state=state,
            active_menu=active_menu,
            data=json.loads(data_json),
        )

    async def save(self, chat_id: int, user_id: int | None, state: ChatState) -> None:
        db_user_id = self._key_user_id(user_id)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_state(chat_id, user_id, message_id, state, active_menu, data_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(chat_id, user_id) DO UPDATE SET
                    message_id = excluded.message_id,
                    state = excluded.state,
                    active_menu = excluded.active_menu,
                    data_json = excluded.data_json
                """,
                (
                    chat_id,
                    db_user_id,
                    state.message_id,
                    state.state,
                    state.active_menu,
                    json.dumps(state.data, ensure_ascii=True),
                ),
            )

    async def delete(self, chat_id: int, user_id: int | None) -> None:
        db_user_id = self._key_user_id(user_id)
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM chat_state WHERE chat_id = ? AND user_id = ?",
                (chat_id, db_user_id),
            )
