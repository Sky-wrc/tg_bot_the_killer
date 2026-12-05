"""Запуск бота «Убийца»."""

from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramNetworkError

from config import load_config
from handlers import setup_routers
from storage import Storage


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    config = load_config()
    db = Storage(config.db_path)
    bot = Bot(
        config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    try:
        try:
            me = await bot.get_me()
        except TelegramNetworkError as error:
            raise SystemExit(
                "Не удалось подключиться к api.telegram.org.\n"
                "До Telegram не доходит сеть: проверь интернет или включи VPN и запусти бота снова.\n"
                f"({error})"
            ) from error
        if not me.username:
            raise SystemExit("У бота нет username. Задай его в BotFather.")
        dispatcher = Dispatcher()
        dispatcher.include_router(setup_routers())
        logging.getLogger(__name__).info("Бот @%s запущен", me.username)
        await dispatcher.start_polling(bot, db=db, bot_username=me.username)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    # На Windows цикл Proactor часто рвёт HTTPS к Telegram с ошибкой
    # «Превышен таймаут семафора». Selector этого не делает.
    if sys.platform == "win32":
        asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(main())
