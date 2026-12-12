from collections import Counter, defaultdict, deque
from collections.abc import Mapping


def point(value):
    if isinstance(value, Mapping):
        value = value.get('position')
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        x, y = value[:2]
        if type(x) is int and type(y) is int:
            return x, y
    return None


def points(values):
    return {p for v in values or [] if (p := point(v)) is not None}


def resources(values):
    result = Counter()
    for value in values or []:
        p = point(value)
        if p is not None:
            amount = value[2] if isinstance(value, (tuple, list)) and len(
                value) == 3 else 1
            if type(amount) is int and amount > 0:
                result[p] += amount
    return result


def records(values):
    return [v for v in values or [] if isinstance(v, Mapping)]


def pocket(mouse, key):
    data = mouse.get('pocket')
    return data.get(key, '?') if isinstance(data, Mapping) else '?'


class ArenaState:
    def __init__(self):
        self.round_id = None
        self.turn = None
        self.arena = {}
        self.floor = set()
        self.walls = set()
        self.visible = set()
        self.visible_walls = set()
        self.coins = Counter()
        self.cheese = Counter()
        self.bags = []
        self.mice = []
        self.enemies = []
        self.balls = []
        self.trap_events = {}
        self.trails = defaultdict(lambda: deque(maxlen=32))
        self.routes = {}
        self.numbers = {}
        self.size = None
        self.exit_cells = set()
        self.visible_exits = set()
        self.exit_pos = None
        self.revision = 0

    def update(self, arena, commands=None, exit_pos=None):
        if (not isinstance(arena, Mapping)
                or 'turnNo' not in arena or 'roundId' not in arena):
            raise ValueError('Arena must contain roundId and turnNo')
        round_id, turn = arena['roundId'], arena['turnNo']
        changed_round = round_id != self.round_id
        if not changed_round and self.turn is not None and turn < self.turn:
            return False
        if changed_round:
            self.__init__()
        new_turn = self.turn != turn
        self.round_id, self.turn = round_id, turn
        self.arena = arena
        self.visible = points(arena.get('cells'))
        self.visible_walls = points(arena.get('walls'))
        self.floor.update(self.visible)
        self.walls.difference_update(self.visible)
        self.walls.update(self.visible_walls)
        self.floor.difference_update(self.walls)
        self.mice = records(arena.get('mice'))
        self.enemies = records(arena.get('enemy'))
        self.bags = records(arena.get('bags'))
        self.coins = resources(arena.get('coins'))
        self.cheese = resources(arena.get('cheese'))
        self.balls = [trap for trap in records(arena.get('traps'))
                      if trap.get('type', 'ball') == 'ball']
        size = point(arena.get('size'))
        if size is not None and min(size) > 0:
            self.size = size
        self.visible_exits = points(arena.get('evacuationCells'))
        self.exit_cells.update(self.visible_exits)
        for event in records(arena.get('trapEvents')):
            p = point(event)
            if p is not None:
                self.trap_events[p] = turn
        if exit_pos is not None:
            p = point(exit_pos)
            if p is not None:
                self.exit_cells.add(p)
        if self.exit_cells:
            self.exit_pos = min(self.exit_cells)
        if new_turn:
            alive = {m.get('id') for m in self.mice}
            for ident in list(self.trails):
                if ident not in alive:
                    del self.trails[ident]
            for m in self.mice:
                ident, p = m.get('id'), point(m)
                if ident is not None and p is not None:
                    trail = self.trails[ident]
                    if not trail or trail[-1] != p:
                        trail.append(p)
            self.routes = {}
        alive = {m.get('id') for m in self.mice if m.get('id') is not None}
        self.numbers = {k: v for k, v in self.numbers.items() if k in alive}
        for m in self.mice:
            ident = m.get('id')
            if ident is not None and ident not in self.numbers:
                used = set(self.numbers.values())
                self.numbers[ident] = next(
                    n for n in range(1, len(used) + 2) if n not in used)
        self.mice.sort(key=lambda m: self.numbers.get(m.get('id'), 999))
        if commands is not None:
            self.set_commands(commands)
        self.revision += 1
        return True

    def restore_memory(self, floor=(), walls=(), exits=()):
        """Merge persisted solver knowledge into the current viewer round."""
        self.walls.update(points(walls))
        self.floor.update(points(floor))
        self.floor.difference_update(self.walls)
        self.exit_cells.update(points(exits))
        if self.exit_cells:
            self.exit_pos = min(self.exit_cells)
        self.revision += 1

    def set_commands(self, commands):
        if isinstance(commands, Mapping):
            if commands.get('roundId',
                            self.round_id) != self.round_id or commands.get(
                'turnNo', self.turn) != self.turn:
                return False
            commands = commands.get('mice', [])
        self.routes = {m['id']: m for m in records(commands) if 'id' in m}
        return True

    def bounds(self):
        groups = [self.floor, self.walls, self.coins, self.cheese,
                  points(self.mice), points(self.enemies), points(self.bags),
                  points(self.balls), self.exit_cells]
        boxes = [(min(x for x, _ in g), min(y for _, y in g),
                  max(x for x, _ in g), max(y for _, y in g)) for g in groups if
                 g]
        if not boxes:
            return None
        return min(b[0] for b in boxes), min(b[1] for b in boxes), max(
            b[2] for b in boxes), max(b[3] for b in boxes)
