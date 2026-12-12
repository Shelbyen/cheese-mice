from core.common_map import neighbors
from core.interfaces import GoalCandidate
from core.memory import RETURN


class FrontierGoalProvider:
    """One representative per reachable cluster; unique fallback endpoints."""

    def candidates(self, ctx, mouse):
        p, speed = ctx.params, max(1, mouse.speed)
        dist, prev = ctx.local(mouse)
        state = ctx.mem.agent(mouse.id)
        origin = ctx.center_turns(mouse.position, speed)
        center_weight = p.center_pull * (2 if state.mode == RETURN else 1)
        unavailable = ctx.reserved(mouse) | ctx.danger | ctx.mem.exit_cells

        def value(cell):
            gain = min(ctx.frontier_gain.get(ctx.cluster(cell), 1), p.gain_cap)
            return p.frontier_gain * gain + center_weight * (origin - ctx.center_turns(cell, speed))

        best = {}
        for cell in dist.keys() & ctx.frontier:
            if not dist[cell] or cell in unavailable:
                continue
            key = ('frontier', ctx.cluster(cell))
            if state.blocked(key, ctx.arena.turn_no):
                continue
            rank = (dist[cell] / speed - value(cell), cell.x, cell.y)
            if key not in best or rank < best[key][0]:
                best[key] = rank, cell
        for key, (_, cell) in best.items():
            yield GoalCandidate(key, cell, dist[cell] / speed, value(cell))

        for cell in neighbors(mouse.position):
            if (ctx.map._inside(cell) and cell not in ctx.map.free
                    and cell not in ctx.map.walls and cell not in unavailable):
                yield GoalCandidate(('probe', cell), cell, 1 / speed,
                                    value(cell) + 1, (cell,))
        if not best:
            res = ctx.fields.pick('frontier', mouse, set())
            if res:
                d, goal, path = res
                if goal not in unavailable:
                    yield GoalCandidate(('frontier', ctx.cluster(goal)), goal,
                                        d / speed, value(goal), path)

        # All fallback movements also go through Hungarian; no duplicate
        # assignment outside the solver. Limit to the best 2*N endpoints.
        options = []
        for pos, d in dist.items():
            if not 0 < d <= mouse.speed or pos in unavailable:
                continue
            if pos in ctx.frontier or any(pos in cells for cells in ctx.mem.items.values()):
                continue
            score = (center_weight * (origin - ctx.center_turns(pos, speed))
                     + d / speed - p.revisit_penalty * state.revisit_cost(pos))
            options.append((score, pos.x, pos.y, pos, d))
        fallback_cost = min(1000.0, p.idle_cost / 2)
        for score, _, _, pos, d in sorted(options, reverse=True)[:2 * len(ctx.arena.mice)]:
            yield GoalCandidate(('roam', pos), pos, d / speed, score - fallback_cost,
                                tuple(ctx.map.path_to(prev, mouse.position, pos)))
