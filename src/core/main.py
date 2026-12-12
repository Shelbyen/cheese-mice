from __future__ import annotations

from abc import ABC

from .explorer import Explorer


class Solver(ABC):
    def __init__(self, global_map):
        self.explorer = Explorer(global_map)

    def step(self, state):
        return self.explorer.explore(state.mouse_pos)
