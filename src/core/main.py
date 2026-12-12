from __future__ import annotations

from core.common_map import CommonMap
from domain.models.action import MiceAction
from domain.models.arena_view import ArenaView
from core.strategies.explorer import Explorer


class Solver:
    def __init__(self):
        self.round_id = None
        self.map = CommonMap()
        self.explorer = Explorer(self.map)

    def step(self, arena: ArenaView) -> list[MiceAction]:
        if arena.round_id != self.round_id:
            self.round_id = arena.round_id
            self.map = CommonMap()
            self.explorer = Explorer(self.map)
        self.map.update(arena.cells, arena.walls)
        taken, actions = set(), []
        for mouse in arena.mice:
            actions.append(self.explorer.action(arena, mouse, taken))
        return actions
