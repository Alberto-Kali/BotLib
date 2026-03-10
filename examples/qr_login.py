from __future__ import annotations

import asyncio
import getpass
import os

from botlib import QRLoginManager


async def main():
    manager = QRLoginManager(
        api_id=int(os.environ["API_ID"]),
        api_hash=os.environ["API_HASH"],
        session=os.getenv("TG_SESSION", "examples/userbot"),
        proxy=os.getenv("TG_PROXY"),
    )
    result = await manager.login_via_qr(password_getter=lambda: getpass.getpass("2FA password: "))
    print(f"Authorized as: id={result.user_id} username={result.username} phone={result.phone}")
    print("")
    print("SESSION_STRING:")
    print(result.session_string)


if __name__ == "__main__":
    asyncio.run(main())
