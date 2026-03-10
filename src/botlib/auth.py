from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Awaitable, Callable
from urllib.parse import unquote, urlparse

import telethon
from qrcode import QRCode
from telethon import TelegramClient
from telethon.sessions import StringSession


PasswordGetter = Callable[[], str | Awaitable[str]]
QRRenderer = Callable[[str], None]


def parse_socks5_proxy(proxy_url: str | None):
    if not proxy_url:
        return None

    parsed = urlparse(proxy_url)
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"socks5", "socks5h"}:
        raise ValueError("Only socks5/socks5h proxies are supported")
    if not parsed.hostname or not parsed.port:
        raise ValueError("Proxy must contain host and port")

    username = unquote(parsed.username) if parsed.username else None
    password = unquote(parsed.password) if parsed.password else None
    rdns = scheme == "socks5h"
    return ("socks5", parsed.hostname, parsed.port, rdns, username, password)


def print_qr_ascii(url: str) -> None:
    qr = QRCode()
    qr.add_data(url)
    qr.print_ascii(invert=True)


@dataclass(slots=True)
class QRLoginResult:
    user_id: int
    username: str | None
    phone: str | None
    session_string: str


class QRLoginManager:
    def __init__(
        self,
        api_id: int,
        api_hash: str,
        *,
        session: str = "userbot",
        proxy: str | None = None,
    ) -> None:
        self.api_id = api_id
        self.api_hash = api_hash
        self.session = session
        self.proxy = parse_socks5_proxy(proxy)

    def build_client(self) -> TelegramClient:
        return TelegramClient(self.session, self.api_id, self.api_hash, proxy=self.proxy)

    async def login_via_qr(
        self,
        *,
        wait_seconds: int = 30,
        qr_renderer: QRRenderer | None = None,
        password_getter: PasswordGetter | None = None,
    ) -> QRLoginResult:
        renderer = qr_renderer or print_qr_ascii
        client = self.build_client()
        await client.connect()

        try:
            if await client.is_user_authorized():
                me = await client.get_me()
            else:
                qr_login = await client.qr_login()
                renderer(qr_login.url)

                authorized = False
                while not authorized:
                    try:
                        await qr_login.wait(timeout=wait_seconds)
                        authorized = True
                    except telethon.errors.SessionPasswordNeededError:
                        if password_getter is None:
                            raise RuntimeError("2FA password required but no password_getter was provided")
                        password = password_getter()
                        if asyncio.iscoroutine(password):
                            password = await password
                        await client.sign_in(password=password)
                        authorized = True
                    except TimeoutError:
                        await qr_login.recreate()
                        renderer(qr_login.url)

                me = await client.get_me()

            return QRLoginResult(
                user_id=me.id,
                username=me.username,
                phone=me.phone,
                session_string=StringSession.save(client.session),
            )
        finally:
            await client.disconnect()
