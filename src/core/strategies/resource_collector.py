from enum import IntEnum

from core.config import MAX_COIN, MAX_CHEESE, MOVE_IN_TURN
from core.strategies.abstract_strategy import AbstractStrategy
from domain.models.action import MiceAction, Move
from domain.models.arena_view import ArenaView, MouseState


class FreeType(IntEnum):
    COIN = -1
    CHEESE = 0
    BAG = 1

def mouse_full(mouse, cell_type) -> bool:
    match cell_type:
        case FreeType.COIN:
            return MAX_COIN + mouse.equipment.belt * 2 - mouse.pocket.coins == 0
        case FreeType.CHEESE:
            return MAX_CHEESE + mouse.equipment.belt * 2 - mouse.pocket.cheese == 0
        case FreeType.BAG:
            return all((mouse.equipment.boots, mouse.equipment.cap, mouse.equipment.armor, mouse.equipment.belt))
    return False


class ResourceCollector(AbstractStrategy):
    def __init__(self, global_map):
        self.global_map = global_map
        self.cell_priority_map = {}

    def set_priority_to_goal(self, mouse: MouseState, cell_pos, cell) -> float:
        if mouse_full(mouse, cell):
            return 0

        k = 0
        match cell:
            case FreeType.COIN:
                k = 3
            case FreeType.CHEESE:
                k = 2
            case _:
                k = int(cell)

        path = self.global_map.find_path(mouse.position, cell_pos)

        if not path:
            return 0.0

        distance = max(1, len(path) - 1)

        return k / distance

    def action(self, arena_view: ArenaView, mouse: MouseState, taken: set) -> MiceAction:
        priority_coins = sorted([(i, self.set_priority_to_goal(mouse, i, FreeType.COIN)) for i in arena_view.coins], key=lambda p: p[1], reverse=True)
        priority_cheese = sorted([(i, self.set_priority_to_goal(mouse, i, FreeType.CHEESE)) for i in arena_view.cheese], key=lambda p: p[1], reverse=True)
        priority_bag = sorted([(i, self.set_priority_to_goal(mouse, i, FreeType.BAG)) for i in arena_view.bags], key=lambda p: p[1], reverse=True)

        all_path = self.global_map.find_path(mouse.position, max((priority_coins, priority_cheese, priority_bag), key=lambda x: x[1])[0])
        move = Move(
            tuple(all_path[0] for _ in range(MOVE_IN_TURN + mouse.equipment.boots)),
        )
        return move
