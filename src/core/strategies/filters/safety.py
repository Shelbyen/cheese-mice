from collections import deque

from core.common_map import CommonMap, N4
from domain.models.action import Move
from domain.models.arena_view import ArenaView, MouseState
from domain.models.common import Coord, Direction

BALL_SPEED = 6
DIRECTIONS = {
    Direction.UP: (0, -1), Direction.DOWN: (0, 1),
    Direction.LEFT: (-1, 0), Direction.RIGHT: (1, 0),
}


def _shift(pos, dx, dy):
    return Coord(pos.x + dx, pos.y + dy)


def _distance(a, b):
    return abs(a.x - b.x) + abs(a.y - b.y)


class BallAvoidance:
    def __init__(self, game_map: CommonMap):
        self.map = game_map

    def danger_cells(self, arena: ArenaView) -> set[Coord]:
        width, height = arena.size
        balls = [t for t in arena.traps if t.type == 'ball' and t.active]
        if not balls:
            return set()
        walls = set(arena.walls)
        free = set(arena.cells)

        def blocked(pos):
            return (pos in walls or pos in self.map.walls
                    or pos.x < 0 or pos.y < 0
                    or (width > 0 and pos.x >= width)
                    or (height > 0 and pos.y >= height))

        danger = set()
        for ball in balls:
            pos = ball.position
            direction = DIRECTIONS.get(ball.facing)
            headings = (direction,) if direction else N4
            states = {(pos, dx, dy) for dx, dy in headings}
            danger.add(pos)
            for _ in range(BALL_SPEED):
                future = set()
                for pos, dx, dy in states:
                    ahead = _shift(pos, dx, dy)
                    if not blocked(ahead):
                        future.add((ahead, dx, dy))
                    if blocked(ahead) or (ahead not in free
                                          and ahead not in self.map.free):
                        # Unknown cells can hide walls; allow both bounce timings.
                        future.add((pos, -dx, -dy))
                        back = _shift(pos, -dx, -dy)
                        if not blocked(back):
                            future.add((back, -dx, -dy))
                danger.update(pos for pos, _, _ in future)
                states = future
        return danger

    def adjust(self, mouse: MouseState, move: Move, danger: set[Coord],
               reserved: set[Coord]) -> Move:
        start = mouse.position
        path = move.path
        if (path and path[-1] not in reserved
                and not any(pos in danger for pos in path)):
            return move
        if not path and start not in danger:
            return move

        target = path[-1] if path else start
        # First search paths with no additional intersections with a ball.
        alternative = self._find(mouse, target, danger, reserved, False)
        if not alternative and start in danger:
            # If already on the predicted path, try to leave it this turn.
            alternative = self._find(mouse, target, danger, reserved, True)
        return Move(mice_id=mouse.id, path=alternative)

    def _find(self, mouse, target, danger, reserved, allow_danger):
        start = mouse.position
        paths = {start: ()}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            path = paths[current]
            if len(path) >= mouse.speed:
                continue
            for dx, dy in N4:
                nxt = _shift(current, dx, dy)
                if nxt in paths or nxt not in self.map.free:
                    continue
                if nxt in self.map.walls:
                    continue
                if not allow_danger and nxt in danger:
                    continue
                paths[nxt] = path + (nxt,)
                queue.append(nxt)

        candidates = [p for p in paths if p != start and p not in danger
                      and p not in reserved]
        if not candidates:
            return ()
        goal = min(candidates, key=lambda p: (
            sum(cell in danger for cell in paths[p]),
            _distance(p, target), len(paths[p]), p.x, p.y))
        return paths[goal]


class SafetyPathFilter:
    """One filter for hazardous cells and landing-cell conflicts."""

    def __init__(self, game_map: CommonMap):
        self.ball = BallAvoidance(game_map)

    def prepare(self, ctx) -> None:
        ctx.danger = (self.ball.danger_cells(ctx.arena)
                      | ctx.mem.active_traps(ctx.arena.turn_no))
        ctx.fields.set_danger(ctx.danger)

    def apply(self, ctx, mouse: MouseState, move: Move) -> Move:
        reserved = ctx.reserved(mouse)
        path = move.path
        if path and not any(p in ctx.danger for p in path):
            # Advance on the planned route rather than circling a blocked cell.
            while path and path[-1] in reserved:
                path = path[:-1]
            if path or mouse.position not in ctx.danger:
                return Move(mouse.id, path)
        return self.ball.adjust(mouse, move, ctx.danger, reserved)
