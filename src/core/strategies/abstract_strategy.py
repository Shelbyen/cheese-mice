from abc import ABC, abstractmethod

from domain.models.action import MiceAction
from domain.models.arena_view import ArenaView, MouseState


class AbstractStrategy(ABC):
    @abstractmethod
    def action(self, arena_view: ArenaView, mouse: MouseState, taken: set) -> MiceAction:
        ...
