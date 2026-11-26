"""Комнаты и игроки в SQLite."""

from __future__ import annotations

import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import logic

MIN_PLAYERS = 3


class NameTakenError(Exception):
    pass


class UserBusyError(Exception):
    pass


@dataclass
class Room:
    id: int
    name: str
    code: str
    mode: str
    status: str
    admin_tg_id: int
    list_message_id: int | None


@dataclass
class Player:
    id: int
    room_id: int
    tg_id: int | None
    username: str | None
    display_name: str
    alive: bool
    target_id: int | None
    pending_kill: bool
    joined: bool


@dataclass
class Membership:
    room: Room
    player: Player | None


@dataclass
class JoinResult:
    status: str
    room: Room | None = None
    player: Player | None = None


@dataclass
class BindResult:
    status: str
    room: Room | None = None
    player: Player | None = None


@dataclass
class KillToggle:
    status: str
    room: Room | None = None
    victim: Player | None = None


@dataclass
class RemovalResult:
    status: str
    room: Room | None = None
    eliminated: Player | None = None
    hunter: Player | None = None
    new_target: Player | None = None
    alive: list[Player] | None = None
    all_players: list[Player] | None = None
    outcome: str | None = None
    reason: str = ""


class Storage:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA busy_timeout = 5000")
        self._migrate()

    def close(self) -> None:
        self.conn.close()

    def _migrate(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS rooms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                name_key TEXT NOT NULL,
                code TEXT NOT NULL UNIQUE,
                mode TEXT NOT NULL CHECK(mode IN ('invite', 'list')),
                status TEXT NOT NULL CHECK(status IN ('lobby', 'playing', 'finished', 'cancelled')),
                admin_tg_id INTEGER NOT NULL,
                list_message_id INTEGER,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_id INTEGER NOT NULL REFERENCES rooms(id),
                tg_id INTEGER,
                username TEXT,
                display_name TEXT NOT NULL,
                alive INTEGER NOT NULL DEFAULT 1,
                target_id INTEGER REFERENCES players(id),
                pending_kill INTEGER NOT NULL DEFAULT 0,
                joined INTEGER NOT NULL DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_rooms_active_name ON rooms(name_key, status);
            CREATE INDEX IF NOT EXISTS idx_players_room ON players(room_id);
            CREATE INDEX IF NOT EXISTS idx_players_tg ON players(tg_id);
            """
        )

    @contextmanager
    def _tx(self) -> Iterator[None]:
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield
        except Exception:
            self.conn.rollback()
            raise
        else:
            self.conn.commit()

    def room_by_id(self, room_id: int) -> Room | None:
        row = self.conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
        return _room(row) if row else None

    def active_room_by_name(self, name: str) -> Room | None:
        row = self.conn.execute(
            """
            SELECT * FROM rooms
            WHERE name_key = ? AND status IN ('lobby', 'playing')
            ORDER BY id DESC
            LIMIT 1
            """,
            (name.casefold(),),
        ).fetchone()
        return _room(row) if row else None

    def active_room_by_code(self, code: str) -> Room | None:
        row = self.conn.execute(
            """
            SELECT * FROM rooms
            WHERE code = ? AND status IN ('lobby', 'playing')
            """,
            (code,),
        ).fetchone()
        return _room(row) if row else None

    def players(self, room_id: int) -> list[Player]:
        return self._players(room_id)

    def player_by_id(self, player_id: int) -> Player | None:
        return self._player_by_id(player_id)

    def membership(self, tg_id: int) -> Membership | None:
        return self._membership(tg_id)

    def set_list_message(self, room_id: int, message_id: int) -> None:
        with self._tx():
            self.conn.execute(
                "UPDATE rooms SET list_message_id = ? WHERE id = ?",
                (message_id, room_id),
            )

    def finish_room(self, room_id: int) -> None:
        with self._tx():
            self.conn.execute(
                "UPDATE rooms SET status = 'finished' WHERE id = ? AND status = 'playing'",
                (room_id,),
            )

    def create_invite_room(
        self,
        name: str,
        admin_tg_id: int,
        admin_username: str | None,
        admin_display: str,
    ) -> Room:
        with self._tx():
            self._ensure_name_free(name)
            if self._membership(admin_tg_id):
                raise UserBusyError
            room_id = self._insert_room(name, "invite", "lobby", admin_tg_id)
            self._insert_player(
                room_id,
                tg_id=admin_tg_id,
                username=admin_username,
                display_name=admin_display,
                joined=True,
            )
            room = self._room_by_id(room_id)
            assert room is not None
            return room

    def create_list_room(
        self,
        name: str,
        admin_tg_id: int,
        admin_username: str | None,
        roster: list[tuple[str, str]],
    ) -> tuple[Room, Player | None]:
        if len(roster) < MIN_PLAYERS:
            raise ValueError("Нужно минимум 3 участника")
        with self._tx():
            self._ensure_name_free(name)
            if self._membership(admin_tg_id):
                raise UserBusyError
            room_id = self._insert_room(name, "list", "playing", admin_tg_id)
            player_ids: list[int] = []
            for username, display_name in roster:
                player_ids.append(
                    self._insert_player(
                        room_id,
                        tg_id=None,
                        username=username,
                        display_name=display_name,
                        joined=False,
                    )
                )
            mapping = logic.assign_circle(player_ids)
            for player_id, target_id in mapping.items():
                self.conn.execute(
                    "UPDATE players SET target_id = ? WHERE id = ?",
                    (target_id, player_id),
                )
            admin_player: Player | None = None
            if admin_username:
                row = self.conn.execute(
                    """
                    SELECT id FROM players
                    WHERE room_id = ? AND lower(username) = ?
                    """,
                    (room_id, admin_username.lower()),
                ).fetchone()
                if row:
                    self.conn.execute(
                        "UPDATE players SET tg_id = ?, joined = 1 WHERE id = ?",
                        (admin_tg_id, row["id"]),
                    )
                    admin_player = self._player_by_id(row["id"])
            room = self._room_by_id(room_id)
            assert room is not None
            return room, admin_player

    def add_lobby_player(
        self,
        room_id: int,
        tg_id: int,
        username: str | None,
        display_name: str,
    ) -> JoinResult:
        with self._tx():
            room = self._room_by_id(room_id)
            if room is None or room.status != "lobby":
                return JoinResult("not_lobby", room)
            member = self._membership(tg_id)
            if member and member.room.id != room_id:
                return JoinResult("busy", member.room, member.player)
            if member and member.room.id == room_id:
                return JoinResult("already", room, member.player)
            player_id = self._insert_player(
                room_id,
                tg_id=tg_id,
                username=username,
                display_name=display_name,
                joined=True,
            )
            return JoinResult("joined", room, self._player_by_id(player_id))

    def leave_lobby(self, tg_id: int) -> JoinResult:
        with self._tx():
            member = self._membership(tg_id)
            if member is None or member.room.status != "lobby" or member.player is None:
                return JoinResult("absent")
            if member.room.admin_tg_id == tg_id:
                return JoinResult("admin", member.room, member.player)
            self.conn.execute("DELETE FROM players WHERE id = ?", (member.player.id,))
            return JoinResult("left", member.room)

    def cancel_room(self, room_id: int, admin_tg_id: int) -> list[Player] | None:
        with self._tx():
            room = self._room_by_id(room_id)
            if room is None or room.status != "lobby" or room.admin_tg_id != admin_tg_id:
                return None
            people = self._players(room_id)
            self.conn.execute(
                "UPDATE rooms SET status = 'cancelled' WHERE id = ?",
                (room_id,),
            )
            return people

    def start_invite_game(self, room_id: int) -> str | list[Player]:
        with self._tx():
            room = self._room_by_id(room_id)
            if room is None or room.status != "lobby" or room.mode != "invite":
                return "not_lobby"
            people = self._players(room_id)
            if len(people) < MIN_PLAYERS:
                return "few"
            mapping = logic.assign_circle([player.id for player in people])
            for player_id, target_id in mapping.items():
                self.conn.execute(
                    "UPDATE players SET target_id = ? WHERE id = ?",
                    (target_id, player_id),
                )
            self.conn.execute(
                "UPDATE rooms SET status = 'playing' WHERE id = ?",
                (room_id,),
            )
            return self._players(room_id)

    def bind_list_player(self, room_id: int, tg_id: int, username: str) -> BindResult:
        with self._tx():
            room = self._room_by_id(room_id)
            if room is None or room.status != "playing" or room.mode != "list":
                return BindResult("not_playing", room)
            member = self._membership(tg_id)
            if member and member.room.id != room_id:
                return BindResult("busy", member.room, member.player)
            row = self.conn.execute(
                """
                SELECT * FROM players
                WHERE room_id = ? AND username IS NOT NULL AND lower(username) = ?
                """,
                (room_id, username.lower()),
            ).fetchone()
            if row is None:
                return BindResult("missing", room)
            player = _player(row)
            if player.tg_id is not None and player.tg_id != tg_id:
                return BindResult("taken", room, player)
            if member and member.player and member.player.id != player.id:
                return BindResult("busy", room, member.player)
            if player.tg_id == tg_id and player.joined:
                return BindResult("already", room, player)
            self.conn.execute(
                "UPDATE players SET tg_id = ?, joined = 1 WHERE id = ?",
                (tg_id, player.id),
            )
            return BindResult("bound", room, self._player_by_id(player.id))

    def toggle_kill(self, tg_id: int) -> KillToggle:
        with self._tx():
            member = self._playing_actor(tg_id)
            if isinstance(member, str):
                return KillToggle(member)
            room, actor = member
            if self._alive_is_finale(room.id):
                return KillToggle("finale", room)
            if actor.target_id is None:
                return KillToggle("no_target", room)
            victim = self._player_by_id(actor.target_id)
            if victim is None or not victim.alive:
                return KillToggle("no_target", room)
            pending = 0 if victim.pending_kill else 1
            self.conn.execute(
                "UPDATE players SET pending_kill = ? WHERE id = ?",
                (pending, victim.id),
            )
            status = "cancelled" if pending == 0 else "set"
            return KillToggle(status, room, self._player_by_id(victim.id))

    def confirm_death(self, tg_id: int) -> RemovalResult:
        return self._remove(tg_id, require_pending=True, reason="kill")

    def leave_game(self, tg_id: int) -> RemovalResult:
        return self._remove(tg_id, require_pending=False, reason="leave")

    def _remove(self, tg_id: int, require_pending: bool, reason: str) -> RemovalResult:
        with self._tx():
            member = self._playing_actor(tg_id)
            if isinstance(member, str):
                return RemovalResult(member, reason=reason)
            room, actor = member
            finale_now = self._alive_is_finale(room.id)
            if finale_now and require_pending:
                return RemovalResult("finale", room=room, reason=reason)
            if require_pending and not actor.pending_kill:
                return RemovalResult("not_pending", room=room, reason=reason)
            people = self._players(room.id)
            mapping: dict[int, int] = {}
            for player in people:
                if player.alive and player.target_id is not None:
                    mapping[player.id] = player.target_id
            if actor.id not in mapping:
                if require_pending or not actor.alive:
                    return RemovalResult("dead", room=room, reason=reason)
                self.conn.execute(
                    """
                    UPDATE players
                    SET alive = 0, pending_kill = 0, target_id = NULL
                    WHERE id = ?
                    """,
                    (actor.id,),
                )
                people = self._players(room.id)
                alive = [player for player in people if player.alive]
                outcome = _outcome(alive)
                self._close_if_over(room.id, outcome)
                return RemovalResult(
                    status="removed",
                    room=room,
                    eliminated=self._player_by_id(actor.id),
                    alive=alive,
                    all_players=people,
                    outcome=outcome,
                    reason=reason,
                )
            eliminated = logic.eliminate(mapping, actor.id)
            self._write_elimination(eliminated, actor.id)
            people = self._players(room.id)
            alive = [player for player in people if player.alive]
            by_id = {player.id: player for player in people}
            outcome = _outcome(alive)
            self._close_if_over(room.id, outcome)
            return RemovalResult(
                status="removed",
                room=room,
                eliminated=by_id.get(actor.id),
                hunter=by_id.get(eliminated.hunter_id) if eliminated.hunter_id else None,
                new_target=by_id.get(eliminated.new_target_id) if eliminated.new_target_id else None,
                alive=alive,
                all_players=people,
                outcome=outcome,
                reason=reason,
            )

    def _close_if_over(self, room_id: int, outcome: str | None) -> None:
        if outcome not in {"finale", "sole", "empty"}:
            return
        self.conn.execute(
            "UPDATE rooms SET status = 'finished' WHERE id = ? AND status = 'playing'",
            (room_id,),
        )

    def _write_elimination(self, eliminated: logic.Elimination, eliminated_id: int) -> None:
        self.conn.execute(
            """
            UPDATE players
            SET alive = 0, pending_kill = 0, target_id = NULL
            WHERE id = ?
            """,
            (eliminated_id,),
        )
        if eliminated.targets:
            if eliminated.new_target_id is not None:
                self.conn.execute(
                    "UPDATE players SET pending_kill = 0 WHERE id = ?",
                    (eliminated.new_target_id,),
                )
            for player_id, target_id in eliminated.targets.items():
                self.conn.execute(
                    "UPDATE players SET target_id = ? WHERE id = ?",
                    (target_id, player_id),
                )
            return
        if eliminated.hunter_id is not None:
            self.conn.execute(
                """
                UPDATE players
                SET target_id = NULL, pending_kill = 0
                WHERE id = ?
                """,
                (eliminated.hunter_id,),
            )

    def _alive_is_finale(self, room_id: int) -> bool:
        people = self._players(room_id)
        mapping = {
            player.id: player.target_id
            for player in people
            if player.alive and player.target_id is not None
        }
        return logic.is_finale(mapping)

    def _playing_actor(self, tg_id: int) -> tuple[Room, Player] | str:
        member = self._membership(tg_id)
        if member is None or member.player is None or member.room.status != "playing":
            return "not_playing"
        if not member.player.alive:
            return "dead"
        return member.room, member.player

    def _ensure_name_free(self, name: str) -> None:
        if self.active_room_by_name(name):
            raise NameTakenError

    def _insert_room(self, name: str, mode: str, status: str, admin_tg_id: int) -> int:
        created = datetime.now(timezone.utc).isoformat()
        cursor = self.conn.execute(
            """
            INSERT INTO rooms (name, name_key, code, mode, status, admin_tg_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (name, name.casefold(), self._new_code(), mode, status, admin_tg_id, created),
        )
        return int(cursor.lastrowid)

    def _insert_player(
        self,
        room_id: int,
        tg_id: int | None,
        username: str | None,
        display_name: str,
        joined: bool,
    ) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO players (
                room_id, tg_id, username, display_name, alive, pending_kill, joined
            ) VALUES (?, ?, ?, ?, 1, 0, ?)
            """,
            (room_id, tg_id, username, display_name, 1 if joined else 0),
        )
        return int(cursor.lastrowid)

    def _new_code(self) -> str:
        for _ in range(5):
            code = secrets.token_hex(8)
            taken = self.conn.execute("SELECT 1 FROM rooms WHERE code = ?", (code,)).fetchone()
            if taken is None:
                return code
        raise RuntimeError("Не удалось выдать код комнаты")

    def _players(self, room_id: int) -> list[Player]:
        rows = self.conn.execute(
            "SELECT * FROM players WHERE room_id = ? ORDER BY id",
            (room_id,),
        ).fetchall()
        return [_player(row) for row in rows]

    def _player_by_id(self, player_id: int) -> Player | None:
        row = self.conn.execute("SELECT * FROM players WHERE id = ?", (player_id,)).fetchone()
        return _player(row) if row else None

    def _room_by_id(self, room_id: int) -> Room | None:
        row = self.conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
        return _room(row) if row else None

    def _membership(self, tg_id: int) -> Membership | None:
        row = self.conn.execute(
            """
            SELECT p.* FROM players p
            JOIN rooms r ON r.id = p.room_id
            WHERE p.tg_id = ? AND r.status IN ('lobby', 'playing')
            ORDER BY p.id DESC
            LIMIT 1
            """,
            (tg_id,),
        ).fetchone()
        if row:
            player = _player(row)
            room = self._room_by_id(player.room_id)
            if room is not None:
                return Membership(room, player)
        admin_row = self.conn.execute(
            """
            SELECT * FROM rooms
            WHERE admin_tg_id = ? AND status IN ('lobby', 'playing')
            ORDER BY id DESC
            LIMIT 1
            """,
            (tg_id,),
        ).fetchone()
        if admin_row:
            return Membership(_room(admin_row), None)
        return None


def _room(row: sqlite3.Row) -> Room:
    return Room(
        id=row["id"],
        name=row["name"],
        code=row["code"],
        mode=row["mode"],
        status=row["status"],
        admin_tg_id=row["admin_tg_id"],
        list_message_id=row["list_message_id"],
    )


def _player(row: sqlite3.Row) -> Player:
    return Player(
        id=row["id"],
        room_id=row["room_id"],
        tg_id=row["tg_id"],
        username=row["username"],
        display_name=row["display_name"],
        alive=bool(row["alive"]),
        target_id=row["target_id"],
        pending_kill=bool(row["pending_kill"]),
        joined=bool(row["joined"]),
    )


def _outcome(alive: list[Player]) -> str | None:
    mapping = {
        player.id: player.target_id
        for player in alive
        if player.target_id is not None
    }
    if logic.is_finale(mapping):
        return "finale"
    if len(alive) == 1:
        return "sole"
    if not alive:
        return "empty"
    return None
