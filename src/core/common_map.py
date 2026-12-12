from collections import deque

from domain.models.common import Coord

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))

class CommonMap:
    def __init__(self):
        self.free: set[Coord] = set()
        self.walls: set[Coord] = set()

    def update(self, cells, walls):
        self.walls.update(walls)
        self.free.update(c for c in cells if c not in self.walls)
        self.free -= self.walls

    def frontier(self) -> set[Coord]:
        out = set()
        for c in self.free:
            for dx, dy in N4:
                n = Coord(c.x + dx, c.y + dy)
                if n not in self.free and n not in self.walls:
                    out.add(c)
                    break
        return out

    def bfs(self, start, blocked=frozenset()):
        dist, prev = {start: 0}, {start: None}
        q = deque([start])
        while q:
            cur = q.popleft()
            for dx, dy in N4:
                n = Coord(cur.x + dx, cur.y + dy)
                if n in self.free and n not in dist and n not in blocked:
                    dist[n] = dist[cur] + 1
                    prev[n] = cur
                    q.append(n)
        return dist, prev

    @staticmethod
    def path_to(prev, start, goal):
        if goal not in prev or goal == start:
            return []
        path = []
        while goal != start:
            path.append(goal)
            goal = prev[goal]
        return path[::-1]
