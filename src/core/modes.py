"""Режимы мышей: EXPLORE (добыча) и RETURN (идти на эвакуацию)."""
from __future__ import annotations

import math

from core.config import MAX_COIN
from core.memory import EXPLORE, RETURN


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
            returning = (mem.agent(m.id).mode == RETURN
                         or coins > 0 and need <= p.return_nearby_turns)
        mem.agent(m.id).mode = RETURN if (full or late or returning) else EXPLORE
