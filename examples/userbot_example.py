from __future__ import annotations

import asyncio
import os

from botlib import BotApp, SQLiteStateStorage


app = BotApp(
    api_id=int(os.environ["API_ID"]),
    api_hash=os.environ["API_HASH"],
    session=os.getenv("TG_SESSION", "examples/userbot"),
    session_string=os.getenv("SESSION_STRING"),
    command_prefix=os.getenv("COMMAND_PREFIX", "."),
    storage=SQLiteStateStorage(os.getenv("BOTLIB_STATE_DB", "examples/userbot-state.sqlite3")),
)


@app.user_command("ping")
async def ping(ctx):
    await ctx.event.reply("pong")


@app.user_command("menu")
async def open_menu(ctx):
    await ctx.show("Userbot screen\n\nЭта команда тоже использует сохранённый screen-state.")


@app.user_command("reset")
async def reset(ctx):
    await ctx.reset(drop_screen=True)
    await ctx.event.reply("state cleared")


if __name__ == "__main__":
    asyncio.run(app.run())
