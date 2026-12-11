from __future__ import annotations

from typing import Dict, Tuple, Any, List

from w9_pathfinding.envs import Graph
from w9_pathfinding.pf import AStar


class Material:
    def __init__(self, cost):
        self.cost = cost


class Map:
    def __init__(
        self,
        global_map: Dict[Tuple[int, int], Any]
    ):
        self._map = dict(global_map)
        self._graph: Graph = Graph()
        self._pos_to_idx: Dict[Tuple[int, int], int] = {}

        self._capacity = len(self._map)
        self._vertex_count = 0
        self._vertex_to_index = {}
        self._index_to_vertex = {}

        self._init_graph()

    def _init_graph(self):
        global_map = self._map.copy()
        self._map.clear()
        self._vertex_count = 0
        self._vertex_to_index = {}
        self._index_to_vertex = {}
        self._graph = Graph(self._capacity)
        self.update(global_map)

    def _double_vertex_capacity(self):
        self._capacity = max(1, self._capacity * 2)
        self._init_graph()

    def _add_tile(self, coord: tuple[int, int], mat: Material) -> int:
        if coord in self._vertex_to_index:
            self._map[coord] = mat
            return self._vertex_to_index[coord]

        if self._vertex_count >= self._capacity:
            self._double_vertex_capacity()

        self._map[coord] = mat
        self._vertex_to_index[coord] = self._vertex_count
        self._index_to_vertex[self._vertex_count] = coord
        self._vertex_count += 1
        return self._vertex_count - 1

    def update(self, new_tiles: Dict[Tuple[int, int], Material]):
        for pos, material in new_tiles.items():
            if material.cost == float('inf'):
                continue
            self._add_tile(pos, material)

        for (x, y), material in new_tiles.items():
            if material.cost == float('inf'):
                continue
            u = self._vertex_to_index[(x, y)]
            for nx, ny in [(x + 1, y), (x, y + 1)]:
                if (nx, ny) in self._vertex_to_index:
                    v = self._vertex_to_index[(nx, ny)]
                    n_mat = self._map[(nx, ny)]
                    if n_mat.cost != float('inf'):
                        self._graph.add_edges(u, v, n_mat.cost)
                        self._graph.add_edges(v, u, material.cost)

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

    @property
    def graph(self) -> Graph:
        if self._graph.num_vertices == 0:
            raise RuntimeError()
        return self._graph

    @property
    def positions(self) -> List[Tuple[int, int]]:
        return list(self._index_to_vertex)
