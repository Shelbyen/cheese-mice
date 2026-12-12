from core.common_map import CommonMap
from domain.models.arena_view import ArenaView, MouseState

RESOURCE_RANGE = 96
ALTERNATIVE_RANGE = 32


class TurnFields:
    def __init__(self, game_map: CommonMap, arena: ArenaView):
        self.map = game_map
        self.arena = arena
        self.starts = {m.position for m in arena.mice}
        self.map.set_size(arena.size)
        self.map.update(self.starts, ())
        self._sources = {}
        self._fields = {}
        self._local = {}

    def sources(self, kind):
        if kind not in self._sources:
            if kind == 'frontier':
                cells = self.map.frontier()
            elif kind == 'bag':
                cells = {bag.position for bag in self.arena.bags}
            elif kind == 'exit':
                cells = set(self.arena.evacuation_cells)
            else:
                cells = set(getattr(self.arena, kind))
            self._sources[kind] = cells & self.map.free
        return self._sources[kind]

    def field(self, kind):
        if kind not in self._fields:
            depth = RESOURCE_RANGE if kind in ('coins', 'cheese', 'bag') else None
            self._fields[kind] = self.map.distance_field(
                self.sources(kind), self.starts, max_depth=depth)
        return self._fields[kind]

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
        if start not in self._local:
            self._local[start] = self.map.bfs(
                start, max_depth=ALTERNATIVE_RANGE)
        dist, prev = self._local[start]
        for pos, steps in dist.items():
            if steps and pos in sources and pos not in taken:
                path = self.map.path_to(prev, start, pos)
                return steps, pos, tuple(path[:mouse.speed])
        return None
