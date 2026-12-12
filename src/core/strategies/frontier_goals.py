from core.common_map import neighbors
from core.interfaces import Cand
from core.memory import RETURN


class FrontierGoals:
    """Кластеры фронтира с направлением к центру и пробой неизвестных клеток."""

    def candidates(self, ctx, mouse):
        p, speed = ctx.params, max(1, mouse.speed)
        dist, _ = ctx.local(mouse)
        size = p.frontier_cell
        returning = ctx.mem.modes.get(mouse.id) == RETURN
        center_weight = p.center_pull * (2 if returning else 1)
        origin = ctx.center_turns(mouse.position, speed)

        def value(cell, key):
            gain = min(ctx.frontier_gain.get(key, 1), p.gain_cap)
            return (p.frontier_gain * gain
                    + center_weight * (origin - ctx.center_turns(cell, speed)))

        best = {}
        for cell in dist.keys() & ctx.frontier:
            d = dist[cell]
            if d == 0:
                continue
            k = (cell.x // size, cell.y // size)
            cost = d / speed - value(cell, k)
            rank = (cost, cell.x, cell.y)
            if k not in best or rank < best[k][0]:
                best[k] = (rank, d, cell)
        for k, (_, d, cell) in best.items():
            yield Cand(('f', k), cell, d / speed, value(cell, k))

        # Frontier includes adjacent unknown cells; the API permits probing them.
        for cell in neighbors(mouse.position):
            if (ctx.map._inside(cell) and cell not in ctx.map.free
                    and cell not in ctx.map.walls and cell not in ctx.danger):
                k = (cell.x // size, cell.y // size)
                yield Cand(('probe', cell), cell, 1 / speed,
                           value(cell, k) + 1.0, (cell,))
        if best:
            return
        res = ctx.fields.pick('frontier', mouse, set())
        if res is not None:
            d, goal, path = res
            k = (goal.x // size, goal.y // size)
            yield Cand(('f', k), goal, d / speed, value(goal, k), path)
