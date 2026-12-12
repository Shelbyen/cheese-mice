from __future__ import annotations

from core.common_map import CommonMap
from core.params import Params
from core.strategy import Strategy
from domain.models.action import MiceAction
from domain.models.arena_view import ArenaView


class Solver:
    def __init__(self, params: Params | None = None):
        self.params = params if params is not None else Params.load()
        self.round_id = None
        self.map = CommonMap()
        self.strategy = Strategy(self.map, self.params)
        self._end_turn: int | None = None

    def set_end_turn(self, turn: int) -> None:
        """Точка расширения: номер хода конца раунда (из /api/rounds)."""
        self._end_turn = turn
        self.strategy.mem.set_end_turn(turn)

    def step(self, arena: ArenaView) -> list[MiceAction]:
        if arena.round_id != self.round_id:
            first_round = self.round_id is None
            self.round_id = arena.round_id
            self.map = CommonMap()
            self.strategy = Strategy(self.map, self.params)
            if first_round and self._end_turn is not None:
                self.strategy.mem.set_end_turn(self._end_turn)
            self._end_turn = None
        self.map.set_size(arena.size)
        self.map.update(arena.cells, arena.walls)
        return self.strategy.action(arena)
