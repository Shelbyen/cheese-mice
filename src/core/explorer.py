import heapq
from enum import Enum
from typing import Any, Tuple, List, Set, Dict

from .common_map import CommonMap


class Cell:
    def __init__(self, cell_type):
        self.cell_type = cell_type

class CellType(Enum):
    FREE = 0
    WALL = 1


class ExplorerMarks(Enum):
    FREE = 0
    WALL = 1
    BORDER = 2

NEIGHBORS_4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def tuple_sum(a: tuple[int, int], b: tuple[int, int]):
    return a[0] + b[0], a[1] + b[1]

def all_cell_neighbors(cells, cell: tuple[int, int]):
    return (cells.get(tuple_sum(cell, NEIGHBORS_4[0])),
        cells.get(tuple_sum(cell, NEIGHBORS_4[1])),
        cells.get(tuple_sum(cell, NEIGHBORS_4[2])),
        cells.get(tuple_sum(cell, NEIGHBORS_4[3])))


class Explorer:
    def __init__(self, global_map: CommonMap):
        self._cells = global_map
        self._border_cells = {}
        self._mark_cells()


    def _mark_cells(self):
        for coord, cell in self._cells.game_map:
            if cell.cell_type != CellType.WALL and not all(all_cell_neighbors(self._cells.game_map, cell)):
                self._border_cells[coord] = ExplorerMarks.BORDER

    def _get_frontier_indices(self) -> Set[int]:
        frontier_indices = set()
        game_map = self._cells.game_map

        for coord, mat in game_map.items():
            if mat.cost == float('inf'):
                continue

            x, y = coord
            for dx, dy in NEIGHBORS_4:
                neighbor = (x + dx, y + dy)
                if neighbor not in game_map:
                    idx = self._cells._vertex_to_index.get(coord)
                    if idx is not None:
                        frontier_indices.add(idx)
                    break

        return frontier_indices

    def explore(self, mouse_cell: Tuple[int, int]) -> Tuple[
                                                          float,
                                                          Tuple[int, int],
                                                          List[Tuple[int, int]]
                                                      ] | None:
        # Получаем стартовый индекс
        start_idx = self._cells._vertex_to_index.get(mouse_cell)
        if start_idx is None:
            return None

        frontier_indices = self._get_frontier_indices()
        if not frontier_indices:
            return None

        dist: Dict[int, float] = {start_idx: 0.0}
        prev: Dict[int, int] = {}

        pq = [(0.0, start_idx)]

        visited: Set[int] = set()

        # BFS btw
        while pq:
            current_cost, current_idx = heapq.heappop(pq)

            if current_idx in visited:
                continue

            visited.add(current_idx)

            if current_idx in frontier_indices:
                path_indices = []
                temp = current_idx
                while temp != start_idx:
                    path_indices.append(temp)
                    temp = prev[temp]
                path_indices.append(start_idx)
                path_indices.reverse()

                path_coords = [self._cells._index_to_vertex[idx] for idx in
                    path_indices]
                target_coords = self._cells._index_to_vertex[current_idx]

                return current_cost, target_coords, path_coords

            try:
                neighbors = self._cells.graph.get_neighbors(current_idx)
            except AttributeError:
                raise NotImplementedError()

            for neighbor_idx, weight in neighbors:
                if neighbor_idx in visited:
                    continue

                new_cost = current_cost + weight

                if new_cost < dist.get(neighbor_idx, float('inf')):
                    dist[neighbor_idx] = new_cost
                    prev[neighbor_idx] = current_idx
                    heapq.heappush(pq, (new_cost, neighbor_idx))
        return None