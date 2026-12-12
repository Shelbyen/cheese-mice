"""Согласованные атаки с учётом исходного направления головы мыши."""
from __future__ import annotations

from core.memory import RETURN
from core.strategies.healer import heal_action
from domain.models.action import Dash
from domain.models.common import Coord, Direction

DIRS = {
    Direction.UP: (0, -1), Direction.DOWN: (0, 1),
    Direction.LEFT: (-1, 0), Direction.RIGHT: (1, 0),
}
OPPOSITE = {
    Direction.UP: Direction.DOWN, Direction.DOWN: Direction.UP,
    Direction.LEFT: Direction.RIGHT, Direction.RIGHT: Direction.LEFT,
}
BACK, SIDE, FRONT = 50, 30, 20


def hit_damage(attack_dir: Direction, target_facing: Direction) -> int:
    if target_facing not in DIRS:
        return FRONT
    if attack_dir == target_facing:
        return BACK
    if attack_dir == OPPOSITE[target_facing]:
        return FRONT
    return SIDE


class Fighter:
    """Планирует потенциально смертельный удар; противник может повернуться."""

    def prepare(self, ctx):
        plan = self._plan(ctx)
        for m in ctx.arena.mice:
            if m.id in plan:
                _, path, _ = plan[m.id]
                ctx.endpoints.add(path[-2] if len(path) > 1 else m.position)

    def decide(self, ctx, mouse):
        plan = self._plan(ctx).get(mouse.id)
        if plan is None:
            return None
        enemy, path, boost = plan
        return Dash(mice_id=mouse.id, boost=boost, target_id=enemy.id,
                    path=path)

    def _plan(self, ctx):
        if 'fight' in ctx.cache:
            return ctx.cache['fight']
        p = ctx.params
        assign = {}
        ctx.cache['fight'] = assign
        if not p.attack_enabled or not ctx.arena.enemies:
            return assign
        fighters = [m for m in ctx.arena.mice
                    if m.dash_cooldown == 0 and m.hp >= p.attack_min_hp
                    and m.pocket.coins <= p.attack_max_own_coins
                    and ctx.mem.modes.get(m.id) != RETURN
                    and m.position not in ctx.danger
                    and heal_action(m) is None]
        claimed = set()
        reserved = set(ctx.endpoints)
        for e in sorted(ctx.arena.enemies,
                        key=lambda e: (-e.pocket.coins, e.hp, e.id)):
            if e.immunity_turns > 0 or e.equipment.armor or e.hp <= 0:
                continue
            by_stop = {}
            for m in fighters:
                if m.id in claimed or m.id not in e.seen_by:
                    continue
                opt = self._approach(ctx, m, e, reserved)
                if opt is None:
                    continue
                dmg, path, steps, boost = opt
                stop = path[-2] if len(path) > 1 else m.position
                rank = (-dmg, boost, steps, m.id)
                if stop not in by_stop or rank < by_stop[stop][0]:
                    by_stop[stop] = (rank, m, opt, stop)
            total, group = 0, []
            for _, m, opt, stop in sorted(by_stop.values(), key=lambda o: o[0]):
                group.append((m, opt, stop))
                total += opt[0]
                if total >= e.hp:
                    break
            if total < e.hp:
                continue
            if len(group) > 1 and e.pocket.coins < p.attack_min_coins:
                continue
            for m, (_, path, _, boost), stop in group:
                assign[m.id] = (e, path, boost)
                claimed.add(m.id)
                reserved.add(stop)
        return assign

    def _approach(self, ctx, mouse, enemy, reserved):
        p = ctx.params
        if mouse.facing not in DIRS:
            return None
        dx, dy = DIRS[mouse.facing]
        start, target = mouse.position, enemy.position
        stop = Coord(target.x - dx, target.y - dy)
        if (stop in reserved or stop in ctx.danger
                or stop in ctx.occupied - {start}
                or stop in ctx.enemy_positions or stop not in ctx.map.free):
            return None
        dist, prev = ctx.local(mouse)
        if stop not in dist:
            return None
        steps = dist[stop]
        rng = p.dash_base_range + 2 * bool(mouse.equipment.boots)
        reach = rng + (p.dash_boost_bonus if mouse.pocket.cheese > 0 else 0)
        if steps > reach:
            return None
        path = tuple(ctx.map.path_to(prev, start, stop))
        if set(path) & ctx.danger:
            return None
        return hit_damage(mouse.facing, enemy.facing), path + (target,), steps, steps > rng
