import random
from typing import List

from core.strategies.abstract_strategy import AbstractStrategy
from domain.models.action import MiceAction
from domain.models.arena_view import ArenaView


class Strategy:
    def __init__(self, strategies: List[AbstractStrategy]):
        self.strategies = strategies

    def action(self, arena_view: ArenaView) -> List[MiceAction]:
        return [random.sample(self.strategies, 1)[0].action(arena_view, mouse) for mouse in arena_view.mice]
