from typing import List, Set

from core.strategies.explorer import Explorer
from core.strategies.resource_collector import ResourceCollector
from domain.models.action import MiceAction
from domain.models.arena_view import ArenaView


class Strategy:
    def __init__(self, game_map):
        self.explorer = Explorer(game_map)
        self.resource_collector: ResourceCollector = ResourceCollector(game_map)

    def action(self, arena_view: ArenaView) -> List[MiceAction]:
        taken, actions = set(), []
        for mouse in arena_view.mice:
            moves = self.resource_collector.action(arena_view, mouse, taken)
            if len(moves.path) != 0:
                actions.append(moves)
            else:
                moves = self.explorer.action(arena_view, mouse, taken)
                actions.append(moves)
        return actions
