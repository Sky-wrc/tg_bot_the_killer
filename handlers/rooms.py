"""Создание комнаты, вход по названию и лобби."""

from __future__ import annotations

import logging
import re
from html import escape

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

import keyboards
import texts
from handlers.common import (
    deliver_opening,
    enter_room,
    publish_room_card,
    restore,
    safe_send,
    telegram_name,
    normalize_room_name,
)
from handlers.states import OutsideTextEntry, RoomFlow
from keyboards import LEAVE_LOBBY_TEXTS
from storage import NameTakenError, Storage, UserBusyError

logger = logging.getLogger(__name__)
router = Router()

_USERNAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{4,31}\Z")
_LIST_HINT = (
    "<i>Пример:</i>\n"
    "<code>@ivan_k Иван\n"
    "@maria Мария Петрова</code>"
)


@router.message(RoomFlow.joining, F.text)
async def join_by_name(
    message: Message,
    state: FSMContext,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    raw = (message.text or "").strip()
    if raw.startswith("/"):
        await message.answer(texts.NEED_NAME_NOT_COMMAND)
        return
    name = normalize_room_name(raw)
    if name is None:
        await message.answer(texts.BAD_NAME)
        return
    room = db.active_room_by_name(name)
    if room is None:
        await message.answer(texts.ROOM_NOT_FOUND)
        return
    await enter_room(message, bot, db, bot_username, room, state)


@router.message(RoomFlow.joining)
async def join_needs_text(message: Message) -> None:
    await message.answer(texts.NEED_TEXT_NAME)


@router.message(RoomFlow.naming, F.text)
async def name_room(message: Message, state: FSMContext, db: Storage) -> None:
    raw = (message.text or "").strip()
    if raw.startswith("/"):
        await message.answer(texts.NEED_NAME_NOT_COMMAND)
        return
    name = normalize_room_name(raw)
    if name is None:
        await message.answer(texts.BAD_NAME)
        return
    if db.active_room_by_name(name):
        await message.answer(texts.NAME_TAKEN)
        return
    await state.set_state(RoomFlow.choosing_mode)
    await state.update_data(room_name=name)
    await message.answer(texts.choose_gathering(name), reply_markup=keyboards.choose_mode())


@router.message(RoomFlow.naming)
async def name_needs_text(message: Message) -> None:
    await message.answer(texts.NEED_TEXT_NAME)


@router.message(RoomFlow.choosing_mode)
async def remind_mode(message: Message) -> None:
    await message.answer(texts.PICK_MODE)


@router.callback_query(RoomFlow.choosing_mode, F.data == "mode:invite")
async def create_invite(
    query: CallbackQuery,
    state: FSMContext,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    data = await state.get_data()
    name = data.get("room_name")
    user = query.from_user
    if not isinstance(name, str) or not name:
        await query.answer("⚠️ Начни создание комнаты заново", show_alert=True)
        return
    try:
        room = db.create_invite_room(
            name,
            user.id,
            user.username,
            telegram_name(user),
        )
    except NameTakenError:
        await state.set_state(RoomFlow.naming)
        await query.answer("⚠️ Название занято", show_alert=True)
        await _reply(query, bot, texts.NAME_TAKEN, keyboards.back())
        return
    except UserBusyError:
        await query.answer("⚠️ Ты уже в комнате", show_alert=True)
        if isinstance(query.message, Message):
            await restore(query.message, bot, db, bot_username, state)
        return
    await state.clear()
    await query.answer("✅ Комната создана")
    await _reply(query, bot, texts.ROOM_CREATED, ReplyKeyboardRemove())
    await publish_room_card(bot, db, room, bot_username)


@router.callback_query(RoomFlow.choosing_mode, F.data == "mode:list")
async def ask_list(query: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await state.set_state(RoomFlow.sending_list)
    await query.answer()
    await _reply(query, bot, texts.ASK_LIST)


@router.callback_query(F.data.in_({"mode:invite", "mode:list"}))
async def mode_is_stale(query: CallbackQuery) -> None:
    await query.answer("⚠️ Начни создание комнаты заново: /start", show_alert=True)


@router.message(RoomFlow.sending_list, F.text)
async def create_from_list(
    message: Message,
    state: FSMContext,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    user = message.from_user
    if user is None:
        return
    try:
        roster = parse_roster(message.text or "")
    except ValueError as error:
        await message.answer(str(error))
        return
    data = await state.get_data()
    name = data.get("room_name")
    if not isinstance(name, str) or not name:
        await state.clear()
        await message.answer(texts.NAME_LOST)
        return
    try:
        room, admin_player = db.create_list_room(
            name,
            user.id,
            user.username,
            roster,
        )
    except NameTakenError:
        await state.set_state(RoomFlow.naming)
        await message.answer(texts.NAME_TAKEN, reply_markup=keyboards.back())
        return
    except UserBusyError:
        await message.answer(texts.LEAVE_CURRENT)
        await restore(message, bot, db, bot_username, state)
        return
    await state.clear()
    await message.answer(texts.LIST_GAME_STARTED, reply_markup=ReplyKeyboardRemove())
    await publish_room_card(bot, db, room, bot_username)
    if admin_player is None or admin_player.target_id is None:
        await message.answer(texts.HOST_ONLY)
        return
    target = db.player_by_id(admin_player.target_id)
    await deliver_opening(bot, admin_player, target, room)
    logger.info("Комната %s начата по списку, игроков: %s", room.id, len(roster))


@router.message(RoomFlow.sending_list)
async def list_needs_text(message: Message) -> None:
    await message.answer(texts.LIST_NEED_TEXT)


@router.callback_query(F.data.startswith("lobby:start:"))
async def start_lobby(
    query: CallbackQuery,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    room_id = _room_id(query.data)
    room = db.room_by_id(room_id) if room_id is not None else None
    if room is None or room.admin_tg_id != query.from_user.id:
        await query.answer("👑 Только создатель комнаты может начать", show_alert=True)
        return
    started = db.start_invite_game(room.id)
    if started == "few":
        await query.answer("👥 Нужно минимум 3 игрока", show_alert=True)
        return
    if not isinstance(started, list):
        await query.answer("⚠️ Эту комнату уже нельзя начать", show_alert=True)
        return
    await query.answer("▶️ Игра началась")
    fresh = db.room_by_id(room.id)
    if fresh is not None:
        await publish_room_card(bot, db, fresh, bot_username)
    by_id = {player.id: player for player in started}
    for player in started:
        if player.target_id is None:
            continue
        await deliver_opening(bot, player, by_id.get(player.target_id), fresh or room)
    logger.info("Комната %s начата по ссылке, игроков: %s", room.id, len(started))


@router.callback_query(F.data.startswith("lobby:cancel:"))
async def cancel_lobby(
    query: CallbackQuery,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    room_id = _room_id(query.data)
    if room_id is None:
        await query.answer("⚠️ Комната не найдена", show_alert=True)
        return
    people = db.cancel_room(room_id, query.from_user.id)
    if people is None:
        await query.answer(
            "❌ Отменить комнату может только создатель, и только до старта",
            show_alert=True,
        )
        return
    await query.answer("❌ Комната отменена")
    room = db.room_by_id(room_id)
    if room is not None:
        await publish_room_card(bot, db, room, bot_username)
        notice = texts.cancelled(room.name)
        for player in people:
            if player.tg_id is not None:
                await safe_send(bot, player.tg_id, notice, keyboards.main_menu())


@router.message(F.text.in_(LEAVE_LOBBY_TEXTS), OutsideTextEntry())
async def leave_lobby(
    message: Message,
    state: FSMContext,
    db: Storage,
    bot: Bot,
    bot_username: str,
) -> None:
    user = message.from_user
    if user is None:
        return
    result = db.leave_lobby(user.id)
    if result.status == "admin":
        await message.answer(texts.ADMIN_CANCEL_HINT)
        return
    if result.status != "left" or result.room is None:
        member = db.membership(user.id)
        if member is not None and member.room.status == "playing":
            await message.answer(texts.GAME_STARTED_NOW)
            await restore(message, bot, db, bot_username, state)
            return
        await message.answer(texts.NOT_IN_LOBBY, reply_markup=keyboards.main_menu())
        return
    await message.answer(texts.LEFT_LOBBY, reply_markup=keyboards.main_menu())
    await publish_room_card(bot, db, result.room, bot_username)


def parse_roster(text: str) -> list[tuple[str, str]]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError(
            "⚠️ <b>Список пустой</b>\n\n"
            "Каждая строка: <code>@username Имя</code>\n"
            f"{_LIST_HINT}"
        )
    if len(lines) > 50:
        raise ValueError("⚠️ Слишком много имён. Максимум <b>50</b>.")
    roster: list[tuple[str, str]] = []
    seen: set[str] = set()
    for index, line in enumerate(lines, start=1):
        parts = line.split(maxsplit=1)
        if len(parts) < 2 or not parts[0].startswith("@"):
            raise ValueError(
                f"⚠️ <b>Строка {index}</b>\n"
                "Нужен формат <code>@username Имя</code>\n"
                f"{_LIST_HINT}"
            )
        username = parts[0][1:]
        if not _USERNAME.fullmatch(username):
            safe = escape(username)
            raise ValueError(
                f"⚠️ <b>Строка {index}</b>\n"
                f"Некорректный юзернейм <code>@{safe}</code>."
            )
        key = username.lower()
        if key in seen:
            safe = escape(username)
            raise ValueError(f"⚠️ Юзернейм <code>@{safe}</code> указан дважды.")
        seen.add(key)
        display = " ".join(parts[1].split())
        if not display or len(display) > 80:
            raise ValueError(f"⚠️ <b>Строка {index}:</b> имя пустое или слишком длинное.")
        roster.append((username, display))
    if len(roster) < 3:
        raise ValueError("⚠️ Нужно минимум <b>3</b> участника.")
    return roster


def _room_id(data: str) -> int | None:
    try:
        return int(data.rsplit(":", 1)[1])
    except (IndexError, ValueError):
        return None


async def _reply(query: CallbackQuery, bot: Bot, text: str, reply_markup=None):
    if isinstance(query.message, Message):
        return await query.message.answer(text, reply_markup=reply_markup)
    return await bot.send_message(query.from_user.id, text, reply_markup=reply_markup)
