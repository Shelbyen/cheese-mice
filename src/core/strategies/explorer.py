from core.strategies.abstract_strategy import AbstractStrategy
from core.turn_fields import TurnFields
from domain.models.action import MiceAction, Move


class Explorer(AbstractStrategy):
    def __init__(self, game_map):
        self.map = game_map

    def action(self, arena_view, mouse, taken: set,
               fields: TurnFields | None = None) -> MiceAction:
        fields = fields if fields is not None else TurnFields(self.map, arena_view)
        result = fields.pick('frontier', mouse, taken)
        if result is None:
            return Move(mice_id=mouse.id, path=())
        _, goal, path = result
        taken.add(goal)
        return Move(mice_id=mouse.id, path=path)
