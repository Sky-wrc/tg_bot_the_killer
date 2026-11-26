"""Тексты, которые видит игрок. Разметка — HTML."""

from __future__ import annotations

from html import escape

from storage import Player, Room


def e(value: str) -> str:
    return escape(value, quote=True)


MENU = (
    "🕷 <b>Убийца</b>\n"
    "\n"
    "📖 <b>Что такое убийца</b> — правила\n"
    "🔗 <b>Подключиться</b> — войти в комнату по названию\n"
    "➕ <b>Создать комнату</b> — открыть свою игру"
)

RULES = (
    "🕷 <b>Что такое убийца</b>\n"
    "\n"
    "Все игроки стоят в одном тайном круге. "
    "У каждого одна жертва, и у каждой жертвы один охотник.\n"
    "\n"
    "🔪 В жизни «убить» можно только <b>наедине</b>, когда нет свидетелей. "
    "Потом охотник жмёт <b>Убить</b>, а жертва подтверждает <b>Убит</b>.\n"
    "\n"
    "🎯 Жертва убитого, которую он ещё не успел убить, переходит охотнику. "
    "Остальные узнают только, <b>кто выбыл</b>, и не узнают новую цель.\n"
    "\n"
    "🚪 <b>Выйти из игры</b> отдаёт вашу жертву тому, кто охотится на вас.\n"
    "👥 <b>Игроки</b> показывает, сколько человек ещё в партии.\n"
    "\n"
    "🏁 Игра идёт, пока не останутся двое — и каждый из них цель другого."
)

ASK_ROOM = (
    "🔗 <b>Подключение</b>\n"
    "\n"
    "Напиши название комнаты.\n"
    "<i>Кнопка «Назад» вернёт в меню.</i>"
)
ASK_NEW_ROOM = (
    "➕ <b>Новая комната</b>\n"
    "\n"
    "Придумай название.\n"
    "<i>От 1 до 50 символов, без текста кнопок.</i>"
)
ASK_LIST = (
    "📝 <b>Список участников</b>\n"
    "\n"
    "Каждая строка: <code>@username Имя</code>\n"
    "\n"
    "<i>Пример:</i>\n"
    "<code>@ivan_k Иван\n"
    "@maria Мария Петрова</code>\n"
    "\n"
    "Нужно минимум <b>3</b> человека, без повторов.\n"
    "После списка игра <b>сразу начнётся</b>, а тебе придёт ссылка — "
    "её нужно разослать всем из списка."
)
ROOM_NOT_FOUND = (
    "⚠️ <b>Комната не найдена</b>\n"
    "\n"
    "Проверь название или нажми <b>Назад</b>."
)
KILL_REQUEST = (
    "⚠️ <b>Тебя пытаются убить</b>\n"
    "\n"
    "Если это правда, нажми <b>Убит</b>."
)
NAME_TAKEN = (
    "⚠️ <b>Название занято</b>\n"
    "\n"
    "Комната с таким именем уже есть. Введи другое."
)
BAD_NAME = (
    "⚠️ <b>Так комнату не назвать</b>\n"
    "\n"
    "Нужно от 1 до 50 символов, и текст не должен совпадать с кнопками."
)
KILL_SENT = "🔪 Запрос ушёл. Жду, пока жертва нажмёт <b>Убит</b>."
KILL_SAVED = (
    "🔪 <b>Запрос сохранён</b>\n"
    "\n"
    "Жертва увидит его, когда откроет бота по ссылке."
)
KILL_CANCELLED = "↩️ Запрос на убийство отменён."
KILL_CANCELLED_VICTIM = "↩️ Попытку убийства отменили."
NOT_PENDING = (
    "⏳ <b>Пока тебя никто не отметил</b>\n"
    "\n"
    "<b>Убит</b> срабатывает только после того, как охотник нажал <b>Убить</b>."
)
NOT_STARTED = "⏳ Игра ещё не началась."
NOT_IN_GAME = "🕷 Сейчас ты не в игре."
ALREADY_DEAD = "💀 Ты уже вне игры."
NO_TARGET = "🎯 Сейчас нет живой жертвы."
LEAVE_CURRENT = "⚠️ Сначала выйди из текущей комнаты."
GAME_ALREADY = "🚫 Игра в этой комнате уже идёт, войти нельзя."
NO_USERNAME = (
    "⚠️ <b>Нет @username</b>\n"
    "\n"
    "В этом режиме Telegram-юзернейм обязателен: по нему бот узнаёт тебя в списке."
)
NOT_IN_LIST = "🚫 Тебя нет в списке этой комнаты."
HOST_NOT_PLAYER = (
    "👑 Ты ведёшь эту комнату и не в списке игроков.\n"
    "Ссылка для остальных уже у тебя."
)
SEAT_TAKEN = "⚠️ Этот юзернейм уже привязан к другому игроку."
JOIN_FAILED = "⚠️ Войти в комнату не получилось."
LINK_DEAD = "🔗 Комната по ссылке не найдена или уже закрыта."
NEED_TEXT_NAME = "✍️ Название нужно прислать текстом или нажми <b>Назад</b>."
NEED_NAME_NOT_COMMAND = "✍️ Введи название комнаты или нажми <b>Назад</b>."
PICK_MODE = "👇 Выбери способ кнопками под сообщением или нажми <b>Назад</b>."
ROOM_CREATED = "✅ <b>Комната создана</b>\n\nСсылка и состав — в следующем сообщении."
LIST_GAME_STARTED = (
    "▶️ <b>Игра началась</b>\n"
    "\n"
    "Ссылку ниже перешли всем, кого записал."
)
HOST_ONLY = "👑 Тебя нет в списке игроков: ты ведёшь комнату и рассылаешь ссылку."
NAME_LOST = "⚠️ Название комнаты потерялось. Нажми <b>Создать комнату</b> ещё раз."
ADMIN_WAIT = "👑 Комната уже создана. Ссылка, список и кнопки — в сообщении комнаты."
HOST_RUNNING = "▶️ Игра идёт. Состав обновляется в сообщении со ссылкой."
GAME_STARTED_NOW = "▶️ Игра уже началась."
NOT_IN_LOBBY = "🚫 Ты не в лобби."
LEFT_LOBBY = "👋 Ты вышел из комнаты."
ADMIN_CANCEL_HINT = "❌ Отменить комнату можно кнопкой под сообщением со ссылкой."
PLAYERS_UNAVAILABLE = "👥 Счётчик доступен, пока ты в комнате."
GAME_CLOSED = "🏁 Игра уже окончена."
GAME_OVER = "🏁 <b>Игра окончена</b>"
ENDED = "🏁 Игра уже закончилась."
LIST_NEED_TEXT = (
    "✍️ Список нужно прислать текстом.\n"
    "\n"
    "<i>Пример:</i>\n"
    "<code>@ivan_k Иван\n"
    "@maria Мария Петрова</code>"
)


def your_target(name: str) -> str:
    return (
        "🎯 <b>Твоя жертва</b>\n"
        f"<b>{e(name)}</b>\n"
        "\n"
        "🔪 <b>Убить</b> — вы наедине и свидетелей нет\n"
        "💀 <b>Убит</b> — подтверди, если убили тебя\n"
        "🚪 <b>Выйти из игры</b> — отдать жертву своему охотнику\n"
        "👥 <b>Игроки</b> — кто ещё в партии"
    )


def new_target(name: str) -> str:
    return f"🎯 <b>Новая жертва</b>\n<b>{e(name)}</b>"


def waiting_in_room(name: str) -> str:
    return (
        f"⏳ Ты в комнате <b>{e(name)}</b>.\n"
        "Жди, пока создатель нажмёт <b>Начать игру</b>."
    )


def choose_gathering(name: str) -> str:
    return (
        f"🕷 Комната <b>{e(name)}</b>\n"
        "\n"
        "Как собрать игроков?"
    )


def person_name(player: Player, mode: str) -> str:
    if mode == "invite" and player.username:
        return f"{player.display_name} (@{player.username})"
    return player.display_name


def lobby_players(players: list[Player]) -> str:
    lines = [f"▪️ {_labeled(player)}" for player in players]
    body = "\n".join(lines) if lines else "—"
    return f"⏳ <b>В комнате: {len(players)}</b>\nЖдём старта.\n\n{body}"


def alive_players(players: list[Player], mode: str) -> str:
    alive = [player for player in players if player.alive]
    lines: list[str] = []
    for player in alive:
        if mode == "list":
            label = e(player.display_name)
            if not player.joined:
                label += " · <i>ещё не открыл бота</i>"
        else:
            label = e(person_name(player, mode))
        lines.append(f"▪️ {label}")
    body = "\n".join(lines) if lines else "—"
    return f"👥 <b>В игре: {len(alive)}</b>\n\n{body}"


def already_out(roster_html: str) -> str:
    return f"💀 <b>Ты уже выбыл</b>\nМожно смотреть, кто ещё играет.\n\n{roster_html}"


def removal_notice(name: str, left: int, *, by_kill: bool) -> str:
    safe = e(name)
    if by_kill:
        head = f"🩸 <b>{safe}</b> убит"
    else:
        head = f"🚪 <b>{safe}</b> вышел из игры"
    return f"{head}\n\nОсталось: <b>{left}</b>"


def you_are_out(notice: str) -> str:
    return f"{notice}\n\n💀 Ты вне игры."


def room_card(room: Room, players: list[Player], link: str) -> str:
    title = e(room.name)
    if room.status == "cancelled":
        return f"❌ Комната <b>{title}</b> отменена."
    if room.status == "finished":
        return f"🏁 Комната <b>{title}</b> закрыта."

    lines: list[str] = []
    alive_count = sum(1 for player in players if player.alive)
    for player in players:
        label = _labeled(player)
        if room.status == "lobby":
            lines.append(f"▪️ {label}")
        elif not player.alive:
            lines.append(f"💀 {label} · <i>выбыл</i>")
        elif room.mode == "list" and not player.joined:
            lines.append(f"⏳ {label} · <i>ещё не зашёл</i>")
        else:
            lines.append(f"✅ {label}")
    roster = "\n".join(lines) if lines else "Пока никого."
    safe_link = e(link)

    if room.status == "lobby":
        return (
            f"🕷 <b>{title}</b>\n"
            "\n"
            f"🔗 <b>Приглашение</b>\n{safe_link}\n"
            "\n"
            f"👥 <b>Игроки: {len(players)}</b>\n{roster}\n"
            "\n"
            "<i>Минимум трое. Когда соберётесь — «Начать игру».</i>"
        )
    if room.mode == "list":
        return (
            f"▶️ <b>{title}</b>\n"
            "Игра идёт. Перешли ссылку всем из списка:\n"
            "\n"
            f"{safe_link}\n"
            "\n"
            f"👥 <b>В игре: {alive_count}</b>\n{roster}"
        )
    return (
        f"▶️ <b>{title}</b>\n"
        "Игра началась.\n"
        "\n"
        f"👥 <b>В игре: {alive_count}</b>\n{roster}"
    )


def cancelled(name: str) -> str:
    return f"❌ Комната <b>{e(name)}</b> отменена."


def finale(first: str, second: str) -> str:
    return (
        "🏁 <b>Финал</b>\n"
        "\n"
        f"В живых остались <b>{e(first)}</b> и <b>{e(second)}</b>.\n"
        "Они цели друг друга. Игра окончена."
    )


def sole(name: str) -> str:
    return f"👑 <b>В живых остался {e(name)}</b>\n\nИгра окончена."


def _labeled(player: Player) -> str:
    name = e(player.display_name)
    if player.username:
        return f"{name} (@{e(player.username)})"
    return name
