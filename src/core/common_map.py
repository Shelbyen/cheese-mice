from __future__ import annotations

import heapq
from enum import Enum
from typing import Dict, Tuple, Any, List, Set

from w9_pathfinding.envs import Graph
from w9_pathfinding.pf import AStar




class Cell:
    def __init__(self, cell_type):
        self.cell_type = cell_type

class CellType(Enum):
    FREE = 0
    WALL = 1


NEIGHBORS_4 = ((1, 0), (-1, 0), (0, 1), (0, -1))

class CommonMap:
    def __init__(
        self,
        global_map: Dict[Tuple[int, int], CellType]
    ):
        self.game_map = dict(global_map)
        self._graph: Graph = Graph()
        self._pos_to_idx: Dict[Tuple[int, int], int] = {}

        self._capacity = len(self.game_map)
        self._vertex_count = 0
        self._vertex_to_index = {}
        self._index_to_vertex = {}

        self._init_graph()

    def _init_graph(self):
        global_map = self.game_map.copy()
        self.game_map.clear()
        self._vertex_count = 0
        self._vertex_to_index = {}
        self._index_to_vertex = {}
        self._graph = Graph(self._capacity)
        self.update(global_map)

    def _double_vertex_capacity(self):
        self._capacity = max(1, self._capacity * 2)
        self._init_graph()

    def _add_tile(self, coord: tuple[int, int], mat: CellType) -> int:
        if coord in self._vertex_to_index:
            self.game_map[coord] = mat
            return self._vertex_to_index[coord]

        if self._vertex_count >= self._capacity:
            self._double_vertex_capacity()

        self.game_map[coord] = mat
        self._vertex_to_index[coord] = self._vertex_count
        self._index_to_vertex[self._vertex_count] = coord
        self._vertex_count += 1
        return self._vertex_count - 1

    def update(self, new_tiles: Dict[Tuple[int, int], CellType]):
        for pos, material in new_tiles.items():
            if material == CellType.WALL:
                continue
            self._add_tile(pos, material)

        for (x, y), material in new_tiles.items():
            if material == CellType.WALL:
                continue
            u = self._vertex_to_index[(x, y)]
            for nx, ny in [(x + 1, y), (x, y + 1)]:
                if (nx, ny) in self._vertex_to_index:
                    v = self._vertex_to_index[(nx, ny)]
                    n_mat = self.game_map[(nx, ny)]
                    if n_mat != CellType.WALL:
                        self._graph.add_edges(u, v, n_mat)
                        self._graph.add_edges(v, u, material)

    def find_path(
        self,
        start: Tuple[int, int],
        goal: Tuple[int, int],
    ) -> List[Tuple[int, int]] | None:
        s_idx = self._vertex_to_index.get(start)
        g_idx = self._vertex_to_index.get(goal)

        if s_idx is None or g_idx is None:
            return None

        finder = AStar(self._graph)
        path_idx = finder.find_path(s_idx, g_idx)

        if not path_idx:
            return None

        return [self._index_to_vertex[i] for i in path_idx]

    def get_frontier_indices(self):
        frontier_indices = set()

        for coord, mat in self.game_map.items():
            if mat == CellType.WALL:
                continue

            x, y = coord
            for dx, dy in NEIGHBORS_4:
                neighbor = (x + dx, y + dy)
                if neighbor not in self.game_map:
                    idx = self._vertex_to_index.get(coord)
                    if idx is not None:
                        frontier_indices.add(idx)
                    break

        return frontier_indices

    def get_path_to_nearest(self, start: Tuple[int, int], goals: List[Tuple[int, int]]) -> List[Tuple[int, int]] | None:
        start_idx = self._vertex_to_index.get(start)
        if start_idx is None:
            return None

        frontier_indices = goals
        if not frontier_indices:
            return None

        dist: Dict[int, float] = {start_idx: 0.0}
        prev: Dict[int, int] = {}

        pq = [(0.0, start_idx)]

        visited: Set[int] = set()

        # BFS btw
        while pq:
            current_cost, current_idx = heapq.heappop(pq)

            if current_idx in visited or current_idx is None:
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

                path_coords = [self._index_to_vertex[idx] for idx in
                    path_indices]
                # target_coords = self._index_to_vertex[current_idx]

                return path_coords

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

    @property
    def graph(self) -> Graph:
        if self._graph.num_vertices == 0:
            raise RuntimeError()
        return self._graph

    @property
    def positions(self) -> List[Tuple[int, int]]:
        return list(self._index_to_vertex)
