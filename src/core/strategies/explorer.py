from core.common_map import CommonMap
from core.config import MOVE_IN_TURN
from core.strategies.abstract_strategy import AbstractStrategy
from domain.models.action import MiceAction, Move


class Explorer(AbstractStrategy):
    def __init__(self, global_map: CommonMap):
        self._cells = global_map

    def action(self, arena_view, mouse) -> MiceAction:
        all_path = self._cells.get_path_to_nearest(mouse.position, self._cells.get_frontier_indices())
        move = Move(
            tuple(all_path[0] for _ in range(MOVE_IN_TURN + mouse.equipment.boots)),
        )
        return move
