from math import ceil

from core.config import MAX_COIN
from core.context import manhattan
from core.interfaces import GoalCandidate
from core.memory import RETURN

RETURN_VALUE = 10000.0


class ExitGoalProvider:
    """Match nearby carriers to distinct exits and price a final pickup."""

    def candidates(self, ctx, mouse):
        if ctx.mem.agent(mouse.id).mode != RETURN or not ctx.fields.sources('exit'):
            return
        field = ctx.fields.field('exit')
        route = field.route(mouse.position, mouse.speed)
        if route is None:
            return
        distance, goal, path = route
        speed = max(1, mouse.speed)
        # Private fallback: advance toward the nearest exit and let the safety
        # filter shorten the path if a higher-priority carrier already landed.
        yield GoalCandidate(('exit', mouse.id), goal, distance / speed,
                            RETURN_VALUE, path)
        if not distance:
            return

        dist, _ = ctx.local(mouse)
        direct = distance <= speed
        priority = 100 + 20 * mouse.pocket.coins
        if direct:
            for pos in ctx.fields.sources('exit') - ctx.reserved(mouse):
                if dist.get(pos, speed + 1) <= speed:
                    yield GoalCandidate(('land', pos), pos, dist[pos] / speed,
                                        RETURN_VALUE + priority)

        room = MAX_COIN + 2 * bool(mouse.equipment.belt) - mouse.pocket.coins
        turns = ceil(distance / speed)
        if room <= 0 or ctx.turns_left < turns or mouse.hp <= 50:
            return
        if any(manhattan(mouse.position, e.position) <= speed + 17
               for e in ctx.arena.enemies):
            return

        unavailable = ctx.reserved(mouse) | ctx.mem.exit_cells | {mouse.position}
        for pos, count in ctx.coin_counts.items():
            if pos in unavailable or dist.get(pos, speed + 1) > speed:
                continue
            onward = field.route(pos, 0)
            if onward:
                remaining = onward[0]
            elif direct:
                # The reverse BFS stops when it reaches the last mouse.
                # Check nearby stacks just outside that explored radius.
                from_exit, _ = ctx.fields.local(goal)
                remaining = from_exit.get(pos)
            else:
                continue
            if remaining is None:
                continue
            extra = 1 + ceil(remaining / speed) - turns
            if ctx.squad_exit_turns is not None:
                # The earlier carrier can collect while the other is still
                # travelling. Charge only a delay to the whole squad.
                extra = max(0, 1 + ceil(remaining / speed) - ctx.squad_exit_turns)
            gain = min(room, count)
            # Spend one extra turn only for a substantial stack with slack.
            if extra > 1 or (extra and (gain < 2 or ctx.turns_left < turns + 2)):
                continue
            bonus = ctx.params.coin_value * gain - extra * ctx.params.coin_value
            if bonus > 0:
                value = RETURN_VALUE + (priority if direct else 0) + bonus
                yield GoalCandidate(('loot', pos), pos, dist[pos] / speed, value)
