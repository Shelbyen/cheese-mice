from core.common_map import CommonMap
from domain.models.arena_view import ArenaView, MouseState

RESOURCE_RANGE = 96
ALTERNATIVE_RANGE = 32


class TurnFields:
    def __init__(self, game_map: CommonMap, arena: ArenaView, mem=None):
        self.map = game_map
        self.arena = arena
        self.mem = mem
        self.starts = {m.position for m in arena.mice}
        self.map.set_size(arena.size)
        self.map.update(self.starts, ())
        self._sources = {}
        self._fields = {}
        self._local = {}
        self._coin_links = {}
        self.danger = frozenset()

    def set_danger(self, danger):
        self.danger = frozenset(danger)
        self._fields.clear()
        self._local.clear()
        self._coin_links.clear()

    def sources(self, kind):
        if kind not in self._sources:
            mem = self.mem
            if kind == 'frontier':
                cells = self.map.frontier()
                if mem is not None:
                    cells -= mem.dead_frontier
            elif kind == 'bag':
                cells = (set(mem.items['bag']) if mem is not None
                         else {bag.position for bag in self.arena.bags})
            elif kind == 'exit':
                cells = (set(mem.exit_cells) if mem is not None
                         else set(self.arena.evacuation_cells))
            elif mem is not None:
                cells = set(mem.items[kind])      # coins / cheese из памяти
            else:
                cells = set(getattr(self.arena, kind))
            self._sources[kind] = cells & self.map.free
        return self._sources[kind]

    def field(self, kind):
        if kind not in self._fields:
            depth = RESOURCE_RANGE if kind in ('coins', 'cheese', 'bag') else None
            self._fields[kind] = self.map.distance_field(
                self.sources(kind), self.starts, max_depth=depth,
                blocked=self.danger)
        return self._fields[kind]

    def local(self, start):
        """Ограниченный BFS от клетки (кеш на ход, общий для мышей в одной клетке)."""
        if start not in self._local:
            self._local[start] = self.map.bfs(
                start, max_depth=ALTERNATIVE_RANGE,
                **({"blocked": self.danger} if self.danger else {}))
        return self._local[start]

    def coin_links(self, start):
        """One-turn distances shared by all mice, including those with boots."""
        if start not in self._coin_links:
            speed = max(m.speed for m in self.arena.mice)
            dist, _ = self.map.bfs(start, max_depth=speed, blocked=self.danger)
            self._coin_links[start] = {p: d for p, d in dist.items()
                                       if d and p in self.sources('coins')}
        return self._coin_links[start]

    def pick(self, kind, mouse: MouseState, taken):
        sources = self.sources(kind)
        if not sources or mouse.speed <= 0:
            return None
        result = self.field(kind).route(mouse.position, mouse.speed)
        if result is None:
            return None
        distance, goal, path = result
        if distance > 0 and goal not in taken:
            return result
        if len(sources) == 1:
            return None
        # When a shared field points at a claimed goal, only look locally.
        start = mouse.position
        dist, prev = self.local(start)
        for pos, steps in dist.items():
            if steps and pos in sources and pos not in taken:
                path = self.map.path_to(prev, start, pos)
                return steps, pos, tuple(path[:mouse.speed])
        return None
