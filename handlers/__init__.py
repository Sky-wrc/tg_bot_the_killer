"""Сборка обработчиков."""

from __future__ import annotations

from aiogram import F, Router

from handlers import game, menu, rooms


def setup_routers() -> Router:
    root = Router()
    root.message.filter(F.chat.type == "private")
    root.callback_query.filter(F.message.chat.type == "private")
    root.include_router(menu.router)
    root.include_router(game.router)
    root.include_router(rooms.router)
    return root
