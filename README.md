# BotLib

Минимальная библиотека поверх `Telethon` для двух сценариев:

- боты с inline-меню и пошаговыми flow, где одно сообщение редактируется вместо спама новыми сообщениями;
- юзерботы с удобным QR-логином, prefix-командами и получением `SESSION_STRING`.

## Установка

```bash
pip install -e .
```

Для локальной разработки на Arch-подобной системе удобнее сразу:

```bash
python -m venv .venv
.venv/bin/pip install -e .
```

## Идея API

```python
signup = app.flow("signup")


@signup.step("name", prompt="Введите имя")
async def step_name(ctx, text):
    return {"name": text}


@signup.step("age", prompt=lambda ctx, data: f"Имя: {data['name']}\nВведите возраст")
async def step_age(ctx, text):
    if not text.isdigit():
        signup.reject("Возраст должен быть числом")
    return {"age": int(text)}


@signup.on_complete
async def finish_signup(ctx, result):
    await ctx.show(f"Готово: {result['name']}, {result['age']}")
```

## Примеры

- [examples/bot_example.py](/home/axalotctl/Проекты/projects/BotLib/examples/bot_example.py)
- [examples/qr_login.py](/home/axalotctl/Проекты/projects/BotLib/examples/qr_login.py)
- [examples/userbot_example.py](/home/axalotctl/Проекты/projects/BotLib/examples/userbot_example.py)

## Что уже есть

- `BotApp` с регистрацией меню, callback-обработчиков, команд и state-based message handlers.
- `app.flow("name")` для декларативных пошаговых сценариев.
- `user_command()` для юзербот-команд с префиксом вроде `.help`.
- `FlowContext.show()` для редактирования текущего экранного сообщения.
- `MemoryStateStorage` и `SQLiteStateStorage` для хранения состояния flow.
- `button()` / `keyboard()` для inline-кнопок.
- `menu_button()` для перехода в меню без ручного `menu:...`.
- `QRLoginManager` для QR-авторизации, 2FA и получения `SESSION_STRING`.

## Persistence

```python
from botlib import BotApp, SQLiteStateStorage

app = BotApp(
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
    storage=SQLiteStateStorage("state.sqlite3"),
)
```

## Userbot Commands

```python
@app.user_command("ping")
async def ping(ctx):
    await ctx.event.reply("pong")
```

По умолчанию используется префикс `.`. Его можно поменять через `command_prefix`.

## Flow DSL

```python
wizard = app.flow("wizard")

@wizard.step("email", prompt="Введите email")
async def email_step(ctx, text):
    if "@" not in text:
        wizard.reject("Некорректный email")
    return {"email": text}

@wizard.step("code", prompt=lambda ctx, data: f"Код отправлен на {data['email']}\nВведите код")
async def code_step(ctx, text):
    return {"code": text}
```

## Ограничения текущей версии

- нет middleware и hook-системы;
- нет TTL/locking для long-running flow;
- примитивы заточены под стиль "одно активное сообщение на чат/пользователя".
