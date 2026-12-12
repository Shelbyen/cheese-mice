import random
from typing import List, Set

from core.strategies.abstract_strategy import AbstractStrategy
from core.strategies.explorer import Explorer
from core.strategies.resource_collector import ResourceCollector
from domain.models.action import MiceAction
from domain.models.arena_view import ArenaView
from domain.models.common import Coord


class Strategy:
    def __init__(self, explorer, resource_collector):
        self.explorer: Explorer = explorer
        self.resource_collector: ResourceCollector = resource_collector

    def action(self, arena_view: ArenaView) -> List[MiceAction]:
        taken: Set[Coord] = set()
        all_mouse_movies = []
        for mouse in arena_view.mice:
            moves = self.resource_collector.action(arena_view, mouse, taken)
            if len(moves.path) != 0:
                taken.add(moves.path[-1])
                all_mouse_movies.append(moves)
            else:
                moves = self.explorer.action(arena_view, mouse, taken)
                taken.add(moves.path[-1])
                all_mouse_movies.append(moves)
        return all_mouse_movies
