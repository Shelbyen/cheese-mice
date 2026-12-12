from enum import IntEnum

from core.common_map import CommonMap
from core.config import MAX_COIN, MAX_CHEESE
from core.strategies.abstract_strategy import AbstractStrategy
from core.turn_fields import TurnFields
from domain.models.action import Move
from domain.models.arena_view import ArenaView, MouseState


class FreeType(IntEnum):
    COIN = -1
    CHEESE = 0
    BAG = 1

def mouse_full(mouse: MouseState, cell_type: FreeType) -> bool:
    match cell_type:
        case FreeType.COIN:
            return MAX_COIN + mouse.equipment.belt * 2 - mouse.pocket.coins <= 0
        case FreeType.CHEESE:
            return MAX_CHEESE + mouse.equipment.belt * 2 - mouse.pocket.cheese <= 0
        case FreeType.BAG:
            return all((mouse.equipment.boots, mouse.equipment.cap, mouse.equipment.armor, mouse.equipment.belt))
    return False


class ResourceCollector(AbstractStrategy):
    def __init__(self, global_map):
        self.map: CommonMap = global_map

    def priority(self, mouse: MouseState, kind: FreeType, steps: int) -> float:
        if mouse_full(mouse, kind):
            return 0.0
        k = {FreeType.COIN: 15, FreeType.CHEESE: 2, FreeType.BAG: 3}[kind]
        return k / max(1, steps)

    def action(self, arena_view: ArenaView, mouse: MouseState, taken: set,
               fields: TurnFields | None = None) -> Move:
        fields = fields if fields is not None else TurnFields(self.map, arena_view)
        kinds = (
            ('coins', FreeType.COIN),
            ('cheese', FreeType.CHEESE),
            ('bag', FreeType.BAG),
        )
        candidates = []
        for name, kind in kinds:
            if mouse_full(mouse, kind):
                continue
            result = fields.pick(name, mouse, taken)
            if result is not None:
                steps, goal, path = result
                candidates.append((self.priority(mouse, kind, steps), goal, path))

        if not candidates:
            return Move(mice_id=mouse.id, path=())

        _, goal, path = max(candidates, key=lambda t: t[0])
        taken.add(goal)
        return Move(mice_id=mouse.id, path=path)
