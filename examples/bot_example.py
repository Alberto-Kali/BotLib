from __future__ import annotations

import os

from botlib import BotApp, SQLiteStateStorage, Screen, button, keyboard, menu_button


app = BotApp(
    api_id=int(os.environ["API_ID"]),
    api_hash=os.environ["API_HASH"],
    bot_token=os.environ["BOT_TOKEN"],
    session=os.getenv("BOT_SESSION", "examples/bot"),
    storage=SQLiteStateStorage(os.getenv("BOTLIB_STATE_DB", "examples/bot-state.sqlite3")),
)
order_flow = app.flow("order")


@app.menu("main")
async def main_menu(ctx):
    name = getattr(await app.client.get_me(), "first_name", "user")
    return Screen(
        text=(
            f"Привет, {name}.\n\n"
            "Это главное меню. Нажатие на кнопку не создаёт новый мусорный экран: "
            "одно сообщение редактируется по ходу сценария."
        ),
        buttons=keyboard(
            [button("Создать заявку", "start_order")],
            [button("Помощь", "help")],
        ),
    )


@app.command("start")
async def start_command(ctx):
    await ctx.open_menu("main")


@app.action("help")
async def show_help(ctx):
    await ctx.show(
        Screen(
            text="Напишите /start, затем двигайтесь по кнопкам. Назад просто открывает прошлое меню.",
            buttons=keyboard([menu_button("Назад", "main")]),
        )
    )


@app.action("start_order")
async def start_order(ctx):
    await order_flow.start(ctx)

@order_flow.step(
    "city",
    prompt=Screen(
        text="Шаг 1/2\n\nНапишите город одним сообщением.",
        buttons=keyboard([menu_button("Отмена", "main")]),
    ),
)
async def step_city(ctx, text: str):
    if len(text) < 2:
        order_flow.reject(
            Screen(
                text="Шаг 1/2\n\nГород слишком короткий. Напишите нормальное название города.",
                buttons=keyboard([menu_button("Отмена", "main")]),
            )
    )
    return {"city": text}


async def step_quantity_prompt(ctx, flow_data: dict):
    return Screen(
        text=f"Шаг 2/2\n\nГород: <b>{flow_data['city']}</b>\nТеперь отправьте количество.",
        buttons=keyboard([menu_button("Отмена", "main")]),
    )


@order_flow.step(
    "quantity",
    prompt=step_quantity_prompt,
)
async def step_quantity(ctx, text: str):
    if not text.isdigit() or int(text) <= 0:
        order_flow.reject(
            Screen(
                text="Шаг 2/2\n\nКоличество должно быть положительным числом.",
                buttons=keyboard([menu_button("Отмена", "main")]),
            )
        )
    return {"quantity": int(text)}


@order_flow.on_complete
async def finish_order(ctx, result: dict):
    await ctx.show(
        Screen(
            text=(
                "Заявка собрана.\n\n"
                f"Город: <b>{result['city']}</b>\n"
                f"Количество: <b>{result['quantity']}</b>"
            ),
            buttons=keyboard([menu_button("В меню", "main")]),
        )
    )


if __name__ == "__main__":
    import asyncio

    asyncio.run(app.run())
