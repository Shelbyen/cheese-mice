from typing import Tuple, List

from .common_map import CommonMap


class Explorer:
    def __init__(self, global_map: CommonMap):
        self._cells = global_map

    def explore(self, mouse_cell: Tuple[int, int]) -> List[Tuple[int, int]] | None:
        return self._cells.get_path_to_nearest(mouse_cell, self._cells.get_frontier_indices())
