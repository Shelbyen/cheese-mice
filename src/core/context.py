from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property

from core.memory import Memory
from core.turn_fields import TurnFields
from domain.models.arena_view import ArenaView, MouseState
from domain.models.common import Coord


def manhattan(a: Coord, b: Coord) -> int:
    return abs(a.x - b.x) + abs(a.y - b.y)


@dataclass
class TurnContext:
    arena: ArenaView
    mem: Memory
    fields: TurnFields
    danger: set[Coord] = field(default_factory=set)
    endpoints: set[Coord] = field(default_factory=set)

    @property
    def map(self):
        return self.fields.map

    @property
    def params(self):
        return self.mem.params

    @property
    def turns_left(self):
        return self.mem.turns_left(self.arena)

    @cached_property
    def center(self):
        exits = self.mem.exit_cells
        if exits:
            return Coord(sum(p.x for p in exits) // len(exits),
                         sum(p.y for p in exits) // len(exits))
        w, h = self.arena.size
        return Coord(w // 2, h // 2) if w and h else None

    @cached_property
    def coin_counts(self):
        return Counter(self.arena.coins)

    @cached_property
    def squad_exit_turns(self):
        mice = self.arena.mice
        if not 1 <= len(mice) <= 2 or not self.mem.exit_cells:
            return None
        if any(self.mem.agent(m.id).squad_peak <= 2 for m in mice):
            return None
        field = self.fields.field('exit')
        arrivals = []
        for m in mice:
            route = field.route(m.position, 0)
            if route is None or m.speed <= 0:
                return None
            arrivals.append((route[0] + m.speed - 1) // m.speed)
        last = max(arrivals)
        # Allow for respawn and a useful next trip. Near the deadline the
        # ordinary endgame policy values the current load over a restart.
        if self.turns_left < last + 5 + self.params.return_margin:
            return None
        return last

    @cached_property
    def occupied(self):
        return {m.position for m in self.arena.mice}

    @cached_property
    def enemy_positions(self):
        return {e.position for e in self.arena.enemies}

    def reserved(self, mouse):
        return (self.occupied - {mouse.position}) | self.endpoints | self.enemy_positions

    @cached_property
    def frontier(self):
        return self.fields.sources('frontier')

    @cached_property
    def frontier_gain(self):
        out = {}
        for p in self.frontier:
            key = self.cluster(p)
            out[key] = out.get(key, 0) + 1
        return out

    def cluster(self, pos):
        size = max(1, self.params.frontier_cell)
        return pos.x // size, pos.y // size

    def local(self, mouse: MouseState):
        return self.fields.local(mouse.position)

    def center_turns(self, pos, speed):
        return manhattan(pos, self.center) / max(1, speed) if self.center else 0.0
