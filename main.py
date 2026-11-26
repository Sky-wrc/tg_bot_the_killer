"""Запуск бота «Убийца»."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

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
    me = await bot.get_me()
    if not me.username:
        raise SystemExit("У бота нет username. Задай его в BotFather.")
    dispatcher = Dispatcher()
    dispatcher.include_router(setup_routers())
    logging.getLogger(__name__).info("Бот @%s запущен", me.username)
    await dispatcher.start_polling(bot, db=db, bot_username=me.username)


if __name__ == "__main__":
    asyncio.run(main())
