from collections import deque

from domain.models.common import Coord

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def neighbors(pos):
    return tuple(Coord(pos.x + dx, pos.y + dy) for dx, dy in N4)


class DistanceField:
    def __init__(self, nodes):
        self.nodes = nodes

    def route(self, start, limit):
        if start not in self.nodes:
            return None
        distance, goal, nxt = self.nodes[start]
        path = []
        while nxt is not None and len(path) < limit:
            path.append(nxt)
            nxt = self.nodes[nxt][2]
        return distance, goal, tuple(path)


class CommonMap:
    def __init__(self):
        self.free: set[Coord] = set()
        self.walls: set[Coord] = set()
        self._frontier: set[Coord] = set()
        self._adjacent: dict[Coord, tuple[Coord, ...]] = {}
        self.size = (0, 0)

    def _inside(self, pos):
        width, height = self.size
        return (pos.x >= 0 and pos.y >= 0
                and (not width or pos.x < width)
                and (not height or pos.y < height))

    def _is_frontier(self, adjacent):
        return any(self._inside(n) and n not in self.free
                   and n not in self.walls for n in adjacent)

    def set_size(self, size):
        size = tuple(size)
        if size == self.size or not all(v > 0 for v in size):
            return
        self.size = size
        self._frontier = {p for p in self.free
                          if self._is_frontier(neighbors(p))}

    def update(self, cells, walls):
        new_walls = set(walls) - self.walls
        new_free = set(cells) - self.free - self.walls - new_walls
        removed = self.free & new_walls
        self.walls.update(new_walls)
        self.free.update(new_free)
        self.free.difference_update(removed)
        changed = new_walls | new_free
        affected = set(changed)
        for p in changed:
            affected.update(neighbors(p))
        for p in affected:
            if p not in self.free:
                self._adjacent.pop(p, None)
                self._frontier.discard(p)
                continue
            adjacent = neighbors(p)
            self._adjacent[p] = tuple(n for n in adjacent if n in self.free)
            if self._is_frontier(adjacent):
                self._frontier.add(p)
            else:
                self._frontier.discard(p)

    def frontier(self) -> set[Coord]:
        return self._frontier.copy()

    def adjacent(self, pos):
        if pos in self._adjacent:
            return self._adjacent[pos]
        return tuple(n for n in neighbors(pos) if n in self.free)

    def bfs(self, start, blocked=frozenset(), max_depth=None):
        dist, prev = {start: 0}, {start: None}
        q = deque([start])
        while q:
            cur = q.popleft()
            depth = dist[cur]
            if max_depth is not None and depth >= max_depth:
                continue
            for n in self.adjacent(cur):
                if n not in dist and n not in blocked:
                    dist[n] = depth + 1
                    prev[n] = cur
                    q.append(n)
        return dist, prev

    def distance_field(self, goals, starts=None, max_depth=None, blocked=frozenset()):
        sources = (set(goals) & self.free) - blocked
        nodes = {p: (0, p, None) for p in sources}
        queue = deque(nodes)
        remaining = None if starts is None else set(starts) - sources - blocked
        adjacent = self._adjacent
        while queue and (remaining is None or remaining):
            cur = queue.popleft()
            depth, goal, _ = nodes[cur]
            if max_depth is not None and depth >= max_depth:
                continue
            for nxt in adjacent[cur]:
                if nxt in nodes or nxt in blocked:
                    continue
                nodes[nxt] = (depth + 1, goal, cur)
                if remaining is not None:
                    remaining.discard(nxt)
                queue.append(nxt)
        return DistanceField(nodes)

    @staticmethod
    def path_to(prev, start, goal):
        if goal not in prev or goal == start:
            return []
        path = []
        while goal != start:
            path.append(goal)
            goal = prev[goal]
        return path[::-1]
