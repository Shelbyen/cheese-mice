"""Режимы мышей: EXPLORE (добыча) и RETURN (идти на эвакуацию)."""
from __future__ import annotations

import math

from core.config import MAX_COIN
from core.memory import EXPLORE, RETURN


def finish_trip(ctx, mouse, capacity, exit_field):
    if ctx.squad_exit_turns is None:
        return False
    # Prefer the last rich pickup when the exit still fits the team schedule.
    # A single coin gets a smaller detour budget than a stack.
    room = capacity - mouse.pocket.coins
    if room <= 0:
        return True
    dist, _ = ctx.local(mouse)
    state = ctx.mem.agent(mouse.id)
    speed = max(1, mouse.speed)
    reserved = ctx.reserved(mouse)
    for pos, count in ctx.coin_counts.items():
        steps = dist.get(pos)
        if steps is None or not 0 < steps <= 3 * speed:
            continue
        if pos in reserved or state.blocked(('loot', pos), ctx.arena.turn_no):
            continue
        onward = exit_field.route(pos, 0)
        if (onward and math.ceil(steps / speed) + math.ceil(onward[0] / speed)
                <= ctx.squad_exit_turns + min(3, count)):
            return False
    return True


def update_modes(ctx) -> None:
    p, mem, arena = ctx.params, ctx.mem, ctx.arena
    field = ctx.fields.field('exit') if ctx.fields.sources('exit') else None
    for m in arena.mice:
        route = field.route(m.position, 0) if field is not None else None
        cap = MAX_COIN + 2 * bool(m.equipment.belt)
        threshold = min(cap, p.return_coins or cap)
        coins = m.pocket.coins
        full = coins >= threshold > 0
        if route is None:
            # Even without a known route, full mice should seek the center.
            late = (coins > 0 and ctx.center is not None
                    and ctx.turns_left <= ctx.center_turns(m.position, m.speed)
                    + p.return_margin)
            returning = (coins > 0 and mem.agent(m.id).mode == RETURN)
        else:
            need = math.ceil(route[0] / max(1, m.speed))
            late = ctx.turns_left <= need + p.return_margin
            returning = (finish_trip(ctx, m, cap, field)
                         or mem.agent(m.id).mode == RETURN
                         or coins > 0 and need <= p.return_nearby_turns)
        mem.agent(m.id).mode = RETURN if (full or late or returning) else EXPLORE
