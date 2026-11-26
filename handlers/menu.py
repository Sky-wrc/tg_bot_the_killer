"""Стартовое меню и возврат."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import keyboards
import texts
from handlers.common import enter_room, restore
from handlers.states import RoomFlow
from keyboards import BACK_TEXTS, CREATE_TEXTS, JOIN_TEXTS, RULES_TEXTS
from storage import Storage

router = Router()


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    payload = (command.args or "").strip()
    if payload:
        room = db.active_room_by_code(payload)
        if room is None:
            await state.clear()
            await message.answer(texts.LINK_DEAD, reply_markup=keyboards.main_menu())
            return
        await enter_room(message, bot, db, bot_username, room, state)
        return
    await restore(message, bot, db, bot_username, state)


@router.message(F.text.in_(RULES_TEXTS))
async def show_rules(message: Message, db: Storage) -> None:
    user = message.from_user
    markup = keyboards.main_menu()
    if user is not None:
        member = db.membership(user.id)
        if member is not None and member.room.status == "playing" and member.player is not None:
            markup = keyboards.game() if member.player.alive else keyboards.spectator()
        elif (
            member is not None
            and member.room.status == "lobby"
            and member.player is not None
            and member.room.admin_tg_id != user.id
        ):
            markup = keyboards.lobby_member()
        elif member is not None:
            markup = None
    await message.answer(texts.RULES, reply_markup=markup)


@router.message(F.text.in_(JOIN_TEXTS))
async def ask_join(
    message: Message,
    state: FSMContext,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    user = message.from_user
    if user is not None and db.membership(user.id):
        await message.answer(texts.LEAVE_CURRENT)
        await restore(message, bot, db, bot_username, state)
        return
    await state.set_state(RoomFlow.joining)
    await message.answer(texts.ASK_ROOM, reply_markup=keyboards.back())


@router.message(F.text.in_(CREATE_TEXTS))
async def ask_create(
    message: Message,
    state: FSMContext,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    user = message.from_user
    if user is not None and db.membership(user.id):
        await message.answer(texts.LEAVE_CURRENT)
        await restore(message, bot, db, bot_username, state)
        return
    await state.set_state(RoomFlow.naming)
    await message.answer(texts.ASK_NEW_ROOM, reply_markup=keyboards.back())


@router.message(F.text.in_(BACK_TEXTS))
async def go_back(
    message: Message,
    state: FSMContext,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    user = message.from_user
    if user is not None and db.membership(user.id):
        await restore(message, bot, db, bot_username, state)
        return
    await state.clear()
    await message.answer(texts.MENU, reply_markup=keyboards.main_menu())
