"""Шаги, где бот ждёт текст, а не кнопку игры."""

from __future__ import annotations

from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message


class RoomFlow(StatesGroup):
    joining = State()
    naming = State()
    choosing_mode = State()
    sending_list = State()


TEXT_STATES = {
    RoomFlow.joining.state,
    RoomFlow.naming.state,
    RoomFlow.sending_list.state,
}


class OutsideTextEntry(Filter):
    async def __call__(self, message: Message, state: FSMContext) -> bool:
        del message
        return await state.get_state() not in TEXT_STATES
