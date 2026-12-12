from __future__ import annotations

from abc import ABC
from typing import List

from domain.models.action import MiceAction
from domain.models.arena_view import ArenaView
from core.strategies.explorer import Explorer


class Solver(ABC):
    def __init__(self, global_map):
        self.explorer = Explorer(global_map)

    def step(self, arena: ArenaView) -> List[MiceAction]:
        actions: List[MiceAction] = []
        for i in arena.mice:
            actions.append(self.explorer.explore(i))
