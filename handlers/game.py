"""Кнопки партии: убить, подтвердить, выйти, посмотреть состав."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.types import Message

import keyboards
import texts
from handlers.common import announce_removal, close_finale, safe_send
from handlers.states import OutsideTextEntry
from keyboards import DEAD_TEXTS, KILL_TEXTS, LEAVE_TEXTS, PLAYERS_TEXTS
from storage import Storage

router = Router()


async def _not_in_game(message: Message, db: Storage, tg_id: int) -> None:
    member = db.membership(tg_id)
    if member is not None and member.room.status == "lobby":
        await message.answer(texts.NOT_STARTED)
        return
    await message.answer(texts.NOT_IN_GAME, reply_markup=keyboards.main_menu())


@router.message(F.text.in_(KILL_TEXTS), OutsideTextEntry())
async def press_kill(
    message: Message,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    user = message.from_user
    if user is None:
        return
    result = db.toggle_kill(user.id)
    if result.status == "not_playing":
        await _not_in_game(message, db, user.id)
        return
    if result.status == "dead":
        await message.answer(texts.ALREADY_DEAD, reply_markup=keyboards.spectator())
        return
    if result.status == "finale" and result.room is not None:
        await close_finale(bot, db, result.room, bot_username)
        return
    if result.status == "no_target":
        await message.answer(texts.NO_TARGET)
        return
    if result.status == "cancelled":
        await message.answer(texts.KILL_CANCELLED)
        if result.victim is not None and result.victim.tg_id is not None:
            await safe_send(bot, result.victim.tg_id, texts.KILL_CANCELLED_VICTIM)
        return
    if result.status != "set":
        return
    if result.victim is not None and result.victim.tg_id is not None:
        await message.answer(texts.KILL_SENT)
        await safe_send(bot, result.victim.tg_id, texts.KILL_REQUEST)
        return
    await message.answer(texts.KILL_SAVED)


@router.message(F.text.in_(DEAD_TEXTS), OutsideTextEntry())
async def press_dead(
    message: Message,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    user = message.from_user
    if user is None:
        return
    result = db.confirm_death(user.id)
    if result.status == "not_playing":
        await _not_in_game(message, db, user.id)
        return
    if result.status == "dead":
        await message.answer(texts.ALREADY_DEAD, reply_markup=keyboards.spectator())
        return
    if result.status == "not_pending":
        await message.answer(texts.NOT_PENDING)
        return
    if result.status == "finale" and result.room is not None:
        await close_finale(bot, db, result.room, bot_username)
        return
    if result.status == "removed":
        await announce_removal(bot, db, result, bot_username)


@router.message(F.text.in_(LEAVE_TEXTS), OutsideTextEntry())
async def press_leave(
    message: Message,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    user = message.from_user
    if user is None:
        return
    result = db.leave_game(user.id)
    if result.status == "not_playing":
        await _not_in_game(message, db, user.id)
        return
    if result.status == "dead":
        await message.answer(texts.ALREADY_DEAD, reply_markup=keyboards.spectator())
        return
    if result.status == "removed":
        await announce_removal(bot, db, result, bot_username)


@router.message(F.text.in_(PLAYERS_TEXTS), OutsideTextEntry())
async def press_players(message: Message, db: Storage) -> None:
    user = message.from_user
    if user is None:
        return
    member = db.membership(user.id)
    if member is None:
        await message.answer(texts.PLAYERS_UNAVAILABLE, reply_markup=keyboards.main_menu())
        return
    people = db.players(member.room.id)
    if member.room.status == "lobby":
        await message.answer(texts.lobby_players(people))
        return
    if member.room.status == "playing":
        await message.answer(texts.alive_players(people, member.room.mode))
        return
    await message.answer(texts.GAME_CLOSED, reply_markup=keyboards.main_menu())
