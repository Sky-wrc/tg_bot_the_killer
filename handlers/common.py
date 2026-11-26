"""Общие шаги: вход в комнату, карточка состава, объявления."""

from __future__ import annotations

import logging

from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, User
from aiogram import Bot

import keyboards
import logic
import texts
from keyboards import RESERVED_NAMES
from storage import Player, RemovalResult, Room, Storage

logger = logging.getLogger(__name__)


def telegram_name(user: User) -> str:
    parts = [user.first_name or "", user.last_name or ""]
    name = " ".join(part for part in parts if part).strip()
    if name:
        return name
    if user.username:
        return user.username
    return "Игрок"


def normalize_room_name(raw: str) -> str | None:
    name = " ".join(raw.split())
    if not name or len(name) > 50 or name.casefold() in RESERVED_NAMES:
        return None
    return name


def room_link(bot_username: str, code: str) -> str:
    return f"https://t.me/{bot_username}?start={code}"


async def safe_send(bot: Bot, chat_id: int, text: str, reply_markup=None):
    try:
        return await bot.send_message(chat_id, text, reply_markup=reply_markup)
    except TelegramAPIError:
        logger.exception("Не удалось отправить сообщение пользователю %s", chat_id)
        return None


async def publish_room_card(bot: Bot, db: Storage, room: Room, bot_username: str) -> None:
    fresh = db.room_by_id(room.id)
    if fresh is None:
        return
    card = texts.room_card(
        fresh,
        db.players(fresh.id),
        room_link(bot_username, fresh.code),
    )
    markup = keyboards.lobby_admin(fresh.id) if fresh.status == "lobby" else keyboards.empty_inline()
    if fresh.list_message_id:
        try:
            await bot.edit_message_text(
                card,
                chat_id=fresh.admin_tg_id,
                message_id=fresh.list_message_id,
                reply_markup=markup,
            )
            return
        except TelegramBadRequest as error:
            if "not modified" in str(error).lower():
                return
        except TelegramAPIError:
            logger.exception("Не удалось обновить список комнаты %s", fresh.id)
            return
    try:
        sent = await bot.send_message(fresh.admin_tg_id, card, reply_markup=markup)
    except TelegramAPIError:
        logger.exception("Не удалось прислать список комнаты %s", fresh.id)
        return
    db.set_list_message(fresh.id, sent.message_id)


async def deliver_opening(bot: Bot, player: Player, target: Player | None, room: Room) -> None:
    if player.tg_id is None or target is None:
        return
    await safe_send(
        bot,
        player.tg_id,
        texts.your_target(texts.person_name(target, room.mode)),
        keyboards.game(),
    )


async def deliver_state(bot: Bot, chat_id: int, db: Storage, room: Room, player: Player) -> None:
    if not player.alive:
        roster = texts.alive_players(db.players(room.id), room.mode)
        await safe_send(bot, chat_id, texts.already_out(roster), keyboards.spectator())
        return
    target = db.player_by_id(player.target_id) if player.target_id else None
    if target is None:
        await safe_send(bot, chat_id, texts.ENDED, keyboards.main_menu())
        return
    await safe_send(
        bot,
        chat_id,
        texts.your_target(texts.person_name(target, room.mode)),
        keyboards.game(),
    )
    if player.pending_kill:
        await safe_send(bot, chat_id, texts.KILL_REQUEST, keyboards.game())


async def restore(
    message: Message,
    bot: Bot,
    db: Storage,
    bot_username: str,
    state: FSMContext,
) -> None:
    await state.clear()
    user = message.from_user
    if user is None:
        return
    member = db.membership(user.id)
    if member is None:
        await message.answer(texts.MENU, reply_markup=keyboards.main_menu())
        return
    room = member.room
    if room.status == "lobby" and user.id == room.admin_tg_id:
        await message.answer(texts.ADMIN_WAIT)
        await publish_room_card(bot, db, room, bot_username)
        return
    if room.status == "lobby" and member.player is not None:
        await message.answer(
            texts.waiting_in_room(room.name),
            reply_markup=keyboards.lobby_member(),
        )
        return
    if member.player is None:
        await message.answer(texts.HOST_RUNNING)
        await publish_room_card(bot, db, room, bot_username)
        return
    await deliver_state(bot, user.id, db, room, member.player)


async def enter_room(
    message: Message,
    bot: Bot,
    db: Storage,
    bot_username: str,
    room: Room,
    state: FSMContext,
) -> None:
    await state.clear()
    user = message.from_user
    if user is None:
        return
    if room.status == "lobby":
        result = db.add_lobby_player(
            room.id,
            user.id,
            user.username,
            telegram_name(user),
        )
        if result.status == "busy":
            await message.answer(texts.LEAVE_CURRENT)
            await restore(message, bot, db, bot_username, state)
            return
        if result.status == "not_lobby":
            await message.answer(texts.GAME_ALREADY, reply_markup=keyboards.main_menu())
            return
        if result.status == "already":
            await restore(message, bot, db, bot_username, state)
            return
        await publish_room_card(bot, db, room, bot_username)
        await message.answer(
            texts.waiting_in_room(room.name),
            reply_markup=keyboards.lobby_member(),
        )
        return

    if room.mode == "invite":
        member = db.membership(user.id)
        if member and member.room.id == room.id and member.player is not None:
            await restore(message, bot, db, bot_username, state)
            return
        await message.answer(texts.GAME_ALREADY, reply_markup=keyboards.main_menu())
        return

    if not user.username:
        await message.answer(texts.NO_USERNAME, reply_markup=keyboards.main_menu())
        return
    bound = db.bind_list_player(room.id, user.id, user.username)
    if bound.status == "busy":
        await message.answer(texts.LEAVE_CURRENT)
        await restore(message, bot, db, bot_username, state)
        return
    if bound.status == "missing":
        member = db.membership(user.id)
        if member is not None and member.room.id == room.id and member.player is None:
            await message.answer(texts.HOST_NOT_PLAYER)
            return
        await message.answer(texts.NOT_IN_LIST, reply_markup=keyboards.main_menu())
        return
    if bound.status == "taken":
        await message.answer(texts.SEAT_TAKEN, reply_markup=keyboards.main_menu())
        return
    if bound.status in {"bound", "already"} and bound.player is not None:
        await publish_room_card(bot, db, room, bot_username)
        await deliver_state(bot, user.id, db, room, bound.player)
        return
    await message.answer(texts.JOIN_FAILED, reply_markup=keyboards.main_menu())


async def announce_removal(
    bot: Bot,
    db: Storage,
    removal: RemovalResult,
    bot_username: str,
) -> None:
    room = removal.room
    eliminated = removal.eliminated
    if room is None or eliminated is None:
        return
    alive = removal.alive or []
    everyone = removal.all_players or []
    text = texts.removal_notice(
        eliminated.display_name,
        len(alive),
        by_kill=removal.reason == "kill",
    )
    for player in everyone:
        if player.tg_id is None:
            continue
        if player.id == eliminated.id:
            body = texts.you_are_out(text)
            markup = keyboards.spectator()
        elif player.alive:
            body = text
            markup = keyboards.game()
        else:
            body = text
            markup = keyboards.spectator()
        await safe_send(bot, player.tg_id, body, markup)
    if (
        removal.hunter is not None
        and removal.hunter.tg_id is not None
        and removal.new_target is not None
    ):
        inherited = texts.person_name(removal.new_target, room.mode)
        await safe_send(
            bot,
            removal.hunter.tg_id,
            texts.new_target(inherited),
            keyboards.game(),
        )
    await finish_outcome(
        bot,
        db,
        room,
        removal.outcome,
        alive,
        everyone,
        bot_username,
    )


async def finish_outcome(
    bot: Bot,
    db: Storage,
    room: Room,
    outcome: str | None,
    alive: list[Player],
    everyone: list[Player],
    bot_username: str,
) -> None:
    if outcome not in {"finale", "sole", "empty"}:
        await publish_room_card(bot, db, room, bot_username)
        return
    db.finish_room(room.id)
    if outcome == "finale" and len(alive) >= 2:
        closing = texts.finale(alive[0].display_name, alive[1].display_name)
    elif outcome == "sole" and alive:
        closing = texts.sole(alive[0].display_name)
    else:
        closing = texts.GAME_OVER
    for player in everyone:
        if player.tg_id is not None:
            await safe_send(bot, player.tg_id, closing, keyboards.main_menu())
    await publish_room_card(bot, db, room, bot_username)


async def close_finale(bot: Bot, db: Storage, room: Room, bot_username: str) -> None:
    fresh = db.room_by_id(room.id)
    if fresh is None or fresh.status != "playing":
        return
    room = fresh
    people = db.players(room.id)
    alive = [player for player in people if player.alive]
    mapping = {
        player.id: player.target_id
        for player in alive
        if player.target_id is not None
    }
    if logic.is_finale(mapping):
        outcome = "finale"
    elif len(alive) == 1:
        outcome = "sole"
    else:
        return
    await finish_outcome(bot, db, room, outcome, alive, people, bot_username)
