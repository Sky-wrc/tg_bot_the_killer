"""Кнопки меню, лобби и партии."""

from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

BTN_RULES = "📖 Что такое убийца"
BTN_JOIN = "🔗 Подключиться"
BTN_CREATE = "➕ Создать комнату"
BTN_BACK = "↩️ Назад"
BTN_KILL = "🔪 Убить"
BTN_DEAD = "💀 Убит"
BTN_LEAVE = "🚪 Выйти из игры"
BTN_PLAYERS = "👥 Игроки"
BTN_LEAVE_LOBBY = "🚶 Выйти из лобби"

RULES_TEXTS = frozenset({BTN_RULES, "Что такое убийца"})
JOIN_TEXTS = frozenset({BTN_JOIN, "Подключиться"})
CREATE_TEXTS = frozenset({BTN_CREATE, "Создать комнату"})
BACK_TEXTS = frozenset({BTN_BACK, "Назад"})
KILL_TEXTS = frozenset({BTN_KILL, "Убить"})
DEAD_TEXTS = frozenset({BTN_DEAD, "Убит"})
LEAVE_TEXTS = frozenset({BTN_LEAVE, "Выйти из игры"})
PLAYERS_TEXTS = frozenset({BTN_PLAYERS, "Игроки"})
LEAVE_LOBBY_TEXTS = frozenset({BTN_LEAVE_LOBBY, "Выйти из лобби"})

RESERVED_NAMES = frozenset(
    label.casefold()
    for label in (
        *RULES_TEXTS,
        *JOIN_TEXTS,
        *CREATE_TEXTS,
        *BACK_TEXTS,
        *KILL_TEXTS,
        *DEAD_TEXTS,
        *LEAVE_TEXTS,
        *PLAYERS_TEXTS,
        *LEAVE_LOBBY_TEXTS,
    )
)


def main_menu() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text=BTN_RULES)
    builder.button(text=BTN_JOIN)
    builder.button(text=BTN_CREATE)
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


def back() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text=BTN_BACK)
    return builder.as_markup(resize_keyboard=True)


def game() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text=BTN_KILL)
    builder.button(text=BTN_DEAD)
    builder.button(text=BTN_LEAVE)
    builder.button(text=BTN_PLAYERS)
    builder.adjust(2, 2)
    return builder.as_markup(resize_keyboard=True, is_persistent=True)


def spectator() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text=BTN_PLAYERS)
    return builder.as_markup(resize_keyboard=True, is_persistent=True)


def lobby_member() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text=BTN_PLAYERS)
    builder.button(text=BTN_LEAVE_LOBBY)
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


def choose_mode() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🔗 По ссылке, пока я не начну", callback_data="mode:invite")
    builder.button(text="📝 По списку участников", callback_data="mode:list")
    builder.adjust(1)
    return builder.as_markup()


def lobby_admin(room_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="▶️ Начать игру", callback_data=f"lobby:start:{room_id}")
    builder.button(text="❌ Отменить комнату", callback_data=f"lobby:cancel:{room_id}")
    builder.adjust(1)
    return builder.as_markup()


def empty_inline() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[])
