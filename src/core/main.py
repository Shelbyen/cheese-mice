from __future__ import annotations

from core.common_map import CommonMap
from core.strategy import Strategy
from domain.models.action import MiceAction
from domain.models.arena_view import ArenaView


class Solver:
    def __init__(self):
        self.round_id = None
        self.map = CommonMap()
        self.strategy = Strategy(self.map)

    def step(self, arena: ArenaView) -> list[MiceAction]:
        if arena.round_id != self.round_id:
            self.round_id = arena.round_id
            self.map = CommonMap()
            self.strategy = Strategy(self.map)
        self.map.update(arena.cells, arena.walls)
        actions = self.strategy.action(arena)
        return actions
