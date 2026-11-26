"""Правила круга: одна цепочка жертв, убийство и выход."""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Elimination:
    """Круг живых после выбывания одного игрока."""

    targets: dict[int, int]
    hunter_id: int | None
    new_target_id: int | None


def assign_circle(
    player_ids: list[int],
    rng: random.Random | None = None,
) -> dict[int, int]:
    """Случайный один цикл: каждый охотится на следующего, последний — на первого."""

    if len(player_ids) < 2:
        raise ValueError("Для круга нужно минимум два игрока")
    if len(set(player_ids)) != len(player_ids):
        raise ValueError("В круге повторяется игрок")
    ids = list(player_ids)
    (rng or random.Random()).shuffle(ids)
    mapping = {ids[i]: ids[(i + 1) % len(ids)] for i in range(len(ids))}
    assert_single_cycle(mapping)
    return mapping


def assert_single_cycle(mapping: dict[int, int]) -> None:
    """Один цикл: у каждого ровно одна цель и ровно один охотник, без петель на себя."""

    if not mapping:
        raise RuntimeError("Пустой круг")
    if any(player_id == target_id for player_id, target_id in mapping.items()):
        raise RuntimeError("Игрок не может быть своей жертвой")
    incoming: dict[int, int] = {}
    for target_id in mapping.values():
        incoming[target_id] = incoming.get(target_id, 0) + 1
    if set(incoming) != set(mapping) or any(count != 1 for count in incoming.values()):
        raise RuntimeError("Круг распался: у кого-то нет ровно одного охотника")
    start = next(iter(mapping))
    seen: set[int] = set()
    current = start
    while current not in seen:
        seen.add(current)
        current = mapping[current]
    if current != start or seen != set(mapping):
        raise RuntimeError("Игроки не собрались в один круг")


def is_finale(mapping: dict[int, int]) -> bool:
    if len(mapping) != 2:
        return False
    first, second = list(mapping)
    return mapping[first] == second and mapping[second] == first


def eliminate(mapping: dict[int, int], eliminated_id: int) -> Elimination:
    """Убрать игрока. Его охотник получает его ещё живую жертву.

    Двое в одном цикле всегда цели друг друга, поэтому выбывание одного
    оставляет единственного выжившего без новой жертвы.
    """

    if eliminated_id not in mapping:
        raise KeyError(eliminated_id)
    hunter_id = _hunter_of(mapping, eliminated_id)
    inherited = mapping[eliminated_id]
    if len(mapping) <= 2:
        return Elimination(targets={}, hunter_id=hunter_id, new_target_id=None)
    if inherited == hunter_id:
        raise RuntimeError("Круг сломан")
    targets = {
        player_id: target_id
        for player_id, target_id in mapping.items()
        if player_id != eliminated_id
    }
    targets[hunter_id] = inherited
    assert_single_cycle(targets)
    return Elimination(
        targets=targets,
        hunter_id=hunter_id,
        new_target_id=inherited,
    )


def _hunter_of(mapping: dict[int, int], target_id: int) -> int:
    hunters = [player_id for player_id, victim_id in mapping.items() if victim_id == target_id]
    if len(hunters) != 1:
        raise RuntimeError("У игрока должен быть ровно один охотник")
    return hunters[0]
