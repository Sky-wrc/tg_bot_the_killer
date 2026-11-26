"""Комната в базе сохраняет один круг до финала."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import logic
import storage


class StorageCircleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.db = storage.Storage(Path(self.directory.name) / "game.db")

    def tearDown(self) -> None:
        self.db.close()
        self.directory.cleanup()

    def test_list_room_stays_one_cycle_until_finale(self) -> None:
        room, admin = self.db.create_list_room(
            "ночь",
            admin_tg_id=1,
            admin_username="ann",
            roster=[
                ("ann", "Анна"),
                ("boris", "Борис"),
                ("vera", "Вера"),
                ("gleb", "Глеб"),
            ],
        )
        self.assertEqual(room.status, "playing")
        self.assertIsNotNone(admin)
        assert admin is not None
        self.assertEqual(admin.tg_id, 1)
        self.assertEqual(admin.display_name, "Анна")

        people = self.db.players(room.id)
        mapping = {player.id: player.target_id for player in people}
        self.assertTrue(all(target is not None for target in mapping.values()))
        logic.assert_single_cycle({pid: tid for pid, tid in mapping.items() if tid is not None})

        alive_ids = [player.id for player in people]
        guard = 0
        while len(alive_ids) > 2:
            guard += 1
            self.assertLess(guard, 10)
            current = {player.id: player for player in self.db.players(room.id)}
            victim_id = current[alive_ids[0]].target_id
            assert victim_id is not None
            victim = current[victim_id]
            self.db.conn.execute(
                "UPDATE players SET tg_id = ?, joined = 1 WHERE id = ?",
                (1000 + victim.id, victim.id),
            )
            self.db.conn.execute(
                "UPDATE players SET pending_kill = 1 WHERE id = ?",
                (victim.id,),
            )
            removal = self.db.confirm_death(1000 + victim.id)
            self.assertEqual(removal.status, "removed")
            alive_ids = [player.id for player in removal.alive or []]
            if removal.outcome is None:
                targets = {
                    player.id: player.target_id
                    for player in removal.alive or []
                    if player.target_id is not None
                }
                logic.assert_single_cycle(targets)

        self.assertEqual(len(alive_ids), 2)
        final_map = {
            player.id: player.target_id
            for player in self.db.players(room.id)
            if player.alive and player.target_id is not None
        }
        self.assertTrue(logic.is_finale(final_map))

    def test_stale_pending_clears_when_hunter_dies(self) -> None:
        room, _admin = self.db.create_list_room(
            "день",
            admin_tg_id=5,
            admin_username=None,
            roster=[("a", "А"), ("b", "Б"), ("c", "В")],
        )
        people = {player.username: player for player in self.db.players(room.id)}
        hunter = next(player for player in people.values() if player.target_id == people["b"].id)
        self.db.conn.execute(
            "UPDATE players SET tg_id = ?, joined = 1, pending_kill = 0 WHERE id = ?",
            (50, hunter.id),
        )
        self.db.conn.execute(
            "UPDATE players SET pending_kill = 1 WHERE id = ?",
            (people["b"].target_id,),
        )
        self.db.conn.execute(
            "UPDATE players SET tg_id = ?, joined = 1, pending_kill = 1 WHERE id = ?",
            (60, people["b"].id),
        )
        removal = self.db.confirm_death(60)
        self.assertEqual(removal.status, "removed")
        inherited = self.db.player_by_id(people["b"].target_id or 0)
        assert inherited is not None
        self.assertFalse(inherited.pending_kill)
        self.assertTrue(logic.is_finale(
            {
                player.id: player.target_id
                for player in self.db.players(room.id)
                if player.alive and player.target_id is not None
            }
        ))

    def test_invite_starts_only_from_three_and_one_circle(self) -> None:
        room = self.db.create_invite_room("лобби", 7, "host", "Хост")
        self.assertEqual(self.db.start_invite_game(room.id), "few")
        self.assertEqual(self.db.add_lobby_player(room.id, 8, "a", "А").status, "joined")
        self.assertEqual(self.db.add_lobby_player(room.id, 9, "b", "Б").status, "joined")
        people = self.db.start_invite_game(room.id)
        self.assertIsInstance(people, list)
        assert isinstance(people, list)
        self.assertEqual(len(people), 3)
        mapping = {
            player.id: player.target_id
            for player in people
            if player.target_id is not None
        }
        logic.assert_single_cycle(mapping)
        fresh = self.db.room_by_id(room.id)
        assert fresh is not None
        self.assertEqual(fresh.status, "playing")

    def test_buttons_confirm_kill_and_close_on_finale(self) -> None:
        room, _admin = self.db.create_list_room(
            "кнопки",
            admin_tg_id=9,
            admin_username=None,
            roster=[("a", "Аня"), ("b", "Боря"), ("c", "Вера"), ("d", "Глеб")],
        )
        for player in self.db.players(room.id):
            self.db.conn.execute(
                "UPDATE players SET tg_id = ?, joined = 1 WHERE id = ?",
                (1000 + player.id, player.id),
            )
        steps = 0
        while True:
            fresh = self.db.room_by_id(room.id)
            assert fresh is not None
            if fresh.status != "playing":
                break
            alive = [player for player in self.db.players(room.id) if player.alive]
            hunter = alive[0]
            assert hunter.tg_id is not None and hunter.target_id is not None
            victim_before = hunter.target_id
            toggled = self.db.toggle_kill(hunter.tg_id)
            self.assertEqual(toggled.status, "set")
            victim = self.db.player_by_id(victim_before)
            assert victim is not None and victim.tg_id is not None
            removal = self.db.confirm_death(victim.tg_id)
            self.assertEqual(removal.status, "removed")
            self.assertEqual(removal.eliminated.id if removal.eliminated else None, victim.id)
            if removal.outcome is None:
                updated = self.db.player_by_id(hunter.id)
                assert updated is not None and removal.new_target is not None
                self.assertEqual(updated.target_id, removal.new_target.id)
                self.assertNotEqual(removal.new_target.id, victim.id)
            steps += 1
            self.assertLess(steps, 6)
        finished = self.db.room_by_id(room.id)
        assert finished is not None
        self.assertEqual(finished.status, "finished")
        self.assertGreaterEqual(steps, 2)

    def test_room_name_ignores_case(self) -> None:
        self.db.create_invite_room("Лобби", 1, None, "А")
        with self.assertRaises(storage.NameTakenError):
            self.db.create_invite_room("лобби", 2, None, "Б")


if __name__ == "__main__":
    unittest.main()
