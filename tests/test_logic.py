"""Круг жертв всегда один, финал тоже один."""

from __future__ import annotations

import random
import unittest

import logic


class CircleTests(unittest.TestCase):
    def test_single_cycle_degrees(self) -> None:
        for size in range(2, 12):
            for seed in range(15):
                mapping = logic.assign_circle(list(range(size)), random.Random(seed))
                logic.assert_single_cycle(mapping)
                incoming: dict[int, int] = {}
                for target_id in mapping.values():
                    incoming[target_id] = incoming.get(target_id, 0) + 1
                self.assertEqual(set(incoming), set(mapping))
                self.assertTrue(all(count == 1 for count in incoming.values()))
                self.assertTrue(all(source != target for source, target in mapping.items()))

    def test_shuffle_is_not_input_order(self) -> None:
        shifted = False
        for seed in range(40):
            mapping = logic.assign_circle([1, 2, 3, 4], random.Random(seed))
            if mapping[1] != 2:
                shifted = True
                break
        self.assertTrue(shifted)

    def test_kill_inherits_and_keeps_one_cycle(self) -> None:
        mapping = {1: 2, 2: 3, 3: 4, 4: 1}
        updated = logic.eliminate(mapping, 2)
        self.assertEqual(updated.hunter_id, 1)
        self.assertEqual(updated.new_target_id, 3)
        self.assertEqual(updated.targets, {1: 3, 3: 4, 4: 1})
        logic.assert_single_cycle(updated.targets)

    def test_leave_same_as_inheritance(self) -> None:
        mapping = {10: 20, 20: 30, 30: 10}
        updated = logic.eliminate(mapping, 20)
        self.assertEqual(updated.hunter_id, 10)
        self.assertEqual(updated.new_target_id, 30)
        self.assertTrue(logic.is_finale(updated.targets))

    def test_shrink_random_circle_to_one_finale(self) -> None:
        for seed in range(20):
            mapping = logic.assign_circle(list(range(7)), random.Random(seed))
            while len(mapping) > 2:
                victim = mapping[min(mapping)]
                updated = logic.eliminate(mapping, victim)
                self.assertGreaterEqual(len(updated.targets), 2)
                logic.assert_single_cycle(updated.targets)
                mapping = updated.targets
            self.assertTrue(logic.is_finale(mapping))

    def test_two_players_leave_a_sole_survivor(self) -> None:
        updated = logic.eliminate({1: 2, 2: 1}, 2)
        self.assertEqual(updated.targets, {})
        self.assertEqual(updated.hunter_id, 1)
        self.assertIsNone(updated.new_target_id)


if __name__ == "__main__":
    unittest.main()
