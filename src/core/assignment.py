"""Задача о назначениях: мыши x цели. Чистый Python, без scipy."""
from __future__ import annotations

from core.interfaces import GoalCandidate

INF = 1e9


def hungarian(a: list[list[float]]) -> list[int]:
    """Минимальное назначение для матрицы n x m (n <= m). Возвращает col для каждой строки."""
    if not a:
        return []
    n, m = len(a), len(a[0])
    if n > m or any(len(row) != m for row in a):
        raise ValueError("Hungarian requires a rectangular matrix with rows <= columns")
    inf = float("inf")
    u, v = [0.0] * (n + 1), [0.0] * (m + 1)
    p, way = [0] * (m + 1), [0] * (m + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [inf] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], inf, 0
            for j in range(1, m + 1):
                if used[j]:
                    continue
                cur = a[i0 - 1][j - 1] - u[i0] - v[j]
                if cur < minv[j]:
                    minv[j], way[j] = cur, j0
                if minv[j] < delta:
                    delta, j1 = minv[j], j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    res = [0] * n
    for j in range(1, m + 1):
        if p[j]:
            res[p[j] - 1] = j - 1
    return res


class Assigner:
    """Exact minimum-cost matching over the currently available candidates."""

    def solve(self, ctx, mice, providers) -> dict[str, GoalCandidate]:
        if not mice:
            return {}
        per_mouse, keys = [], {}
        for mouse in mice:
            state = ctx.mem.agent(mouse.id)
            best = {}
            reserved = ctx.reserved(mouse)
            for provider in providers:
                for candidate in provider.candidates(ctx, mouse):
                    if state.blocked(candidate.key, ctx.arena.turn_no):
                        continue
                    path = path_for(ctx, mouse, candidate)
                    original_length = len(path)
                    while path and path[-1] in reserved:
                        path = path[:-1]
                    if not path and not (candidate.key[0] == 'exit'
                                         and candidate.pos == mouse.position):
                        continue
                    if any(pos in ctx.danger for pos in path):
                        continue
                    # Discard loot targets that cannot be collected this turn
                    # because an ally/enemy occupies the destination.
                    if candidate.key[0] == 'loot' and candidate.pos in reserved:
                        continue
                    endpoint = path[-1] if path else mouse.position
                    cost = candidate.turns - candidate.value
                    cost += (original_length - len(path)) / max(1, mouse.speed)
                    cost += ctx.params.revisit_penalty * state.revisit_cost(endpoint)
                    if (state.goal and state.goal.key == candidate.key
                            and state.goal.pos == candidate.pos):
                        cost -= ctx.params.stick
                    if candidate.key not in best or cost < best[candidate.key][0]:
                        best[candidate.key] = (cost, candidate._replace(path=path))
            for key in best:
                keys.setdefault(key, len(keys))
            per_mouse.append(best)

        n, k = len(mice), len(keys)
        costs = [[INF] * k + [ctx.params.idle_cost] * n for _ in range(n)]
        for i, best in enumerate(per_mouse):
            for key, (cost, _) in best.items():
                costs[i][keys[key]] = cost
        columns = hungarian(costs)
        by_col = list(keys)
        return {mice[i].id: per_mouse[i][by_col[j]][1]
                for i, j in enumerate(columns) if j < k and costs[i][j] < INF / 2}


def path_for(ctx, mouse, candidate: GoalCandidate) -> tuple:
    if candidate.path is not None:
        return tuple(candidate.path[:mouse.speed])
    _, prev = ctx.local(mouse)
    return tuple(ctx.map.path_to(prev, mouse.position, candidate.pos)[:mouse.speed])
