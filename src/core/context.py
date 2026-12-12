from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

from core.common_map import CommonMap
from core.memory import Memory
from core.params import Params
from core.turn_fields import TurnFields
from domain.models.arena_view import ArenaView, MouseState
from domain.models.common import Coord


def manhattan(a: Coord, b: Coord) -> int:
    return abs(a.x - b.x) + abs(a.y - b.y)


@dataclass
class Ctx:
    """Всё, что нужно стратегиям на этом ходу."""
    arena: ArenaView
    map: CommonMap
    mem: Memory
    params: Params
    fields: TurnFields
    center: Coord | None
    turns_left: int
    danger: set = field(default_factory=set)       # клетки под шарами
    endpoints: set = field(default_factory=set)    # конечные клетки уже решивших мышей
    cache: dict = field(default_factory=dict)      # произвольный кеш стратегий на ход

    @cached_property
    def occupied(self) -> set:
        return {m.position for m in self.arena.mice}

    @cached_property
    def enemy_positions(self) -> set:
        return {e.position for e in self.arena.enemies}

    @cached_property
    def frontier(self) -> set:
        return self.fields.sources("frontier")

    @cached_property
    def frontier_gain(self) -> dict:
        size = self.params.frontier_cell
        out: dict = {}
        for c in self.frontier:
            k = (c.x // size, c.y // size)
            out[k] = out.get(k, 0) + 1
        return out

    def local(self, mouse: MouseState):
        """(dist, prev) ограниченного BFS от мыши, общий кеш на ход."""
        return self.fields.local(mouse.position)

    def center_turns(self, pos: Coord, speed: int) -> float:
        if self.center is None:
            return 0.0
        return manhattan(pos, self.center) / max(1, speed)
