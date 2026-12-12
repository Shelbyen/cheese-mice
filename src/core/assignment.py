"""Задача о назначениях: мыши x цели. Чистый Python, без scipy."""
from __future__ import annotations

from core.interfaces import Cand
from domain.models.action import Move

INF = 1e9


def hungarian(a: list[list[float]]) -> list[int]:
    """Минимальное назначение для матрицы n x m (n <= m). Возвращает col для каждой строки."""
    n, m = len(a), len(a[0])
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
    def solve(self, ctx, mice, providers) -> dict[str, Cand]:
        """mouse_id -> выбранная Cand (мыши без цели в результат не попадают)."""
        if not mice:
            return {}
        stick = ctx.params.stick
        per_mouse: list[dict] = []
        keys: dict = {}
        for m in mice:
            best: dict = {}
            for prov in providers:
                for c in prov.candidates(ctx, m):
                    cost = c.turns - c.value
                    if ctx.mem.last_key.get(m.id) == c.key:
                        cost -= stick
                    if c.key not in best or cost < best[c.key][0]:
                        best[c.key] = (cost, c)
                    keys.setdefault(c.key, len(keys))
            per_mouse.append(best)

        n, k = len(mice), len(keys)
        cols = k + n                                  # + по «пустой» цели на мышь
        idle = ctx.params.idle_cost
        a = [[INF] * k + [idle] * n for _ in range(n)]
        for i, best in enumerate(per_mouse):
            for key, (cost, _) in best.items():
                a[i][keys[key]] = cost
        pick = hungarian(a)

        by_col = list(keys)
        result = {}
        for i, j in enumerate(pick):
            if j < k and a[i][j] < INF / 2:
                result[mice[i].id] = per_mouse[i][by_col[j]][1]
        return result


def path_for(ctx, mouse, cand: Cand) -> tuple:
    """Путь на этот ход до цели (не длиннее speed)."""
    if cand.path is not None:
        return tuple(cand.path[:mouse.speed])
    _, prev = ctx.local(mouse)
    return tuple(ctx.map.path_to(prev, mouse.position, cand.pos)[:mouse.speed])
