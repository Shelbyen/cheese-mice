from math import ceil

from core.config import MAX_COIN, MAX_CHEESE
from core.interfaces import GoalCandidate
from core.memory import RETURN


def chain_values(ctx, mouse, dist, valid, room, near_exit):
    """Estimate up to three consecutive pickups. Only the first is committed."""
    speed = max(1, mouse.speed)
    if room <= 1 or ctx.turns_left < 3:
        return {}
    visible = valid.intersection(ctx.coin_counts) - ctx.mem.exit_cells - ctx.endpoints
    nearby = [p for p in visible if dist.get(p, 4 * speed) <= 3 * speed]
    if len(nearby) <= len(ctx.arena.mice):
        return {}

    # Bound the search on dense maps. Prefer stacks reachable early.
    nearby.sort(key=lambda p: (ceil(dist[p] / speed), -ctx.coin_counts[p],
                               dist[p], p.x, p.y))
    targets = set(nearby[:12])
    values = {}
    for first in nearby[:12]:
        if dist[first] > speed:
            break
        gain = min(room, ctx.coin_counts[first])
        if gain == room or first in near_exit:
            continue
        best = gain
        for second, steps in ctx.fields.coin_links(first).items():
            if steps > speed or second not in targets:
                continue
            second_gain = min(room - gain, ctx.coin_counts[second])
            score = gain + 0.65 * second_gain
            best = max(best, score)
            left = room - gain - second_gain
            if left and second not in near_exit and ctx.turns_left >= 4:
                third_gain = max((ctx.coin_counts[p]
                                  for p, d in ctx.fields.coin_links(second).items()
                                  if p in targets and p != first and d <= speed),
                                 default=0)
                best = max(best, score + 0.4 * min(left, third_gain))
        values[first] = best
    return values


class LootGoalProvider:
    """One exclusive target per loot cell, regardless of item type."""

    def candidates(self, ctx, mouse):
        if ctx.mem.agent(mouse.id).mode == RETURN:
            return
        p, speed = ctx.params, max(1, mouse.speed)
        belt = 2 * bool(mouse.equipment.belt)
        coin_room = max(0, MAX_COIN + belt - mouse.pocket.coins)
        cheese_room = mouse.pocket.cheese < MAX_CHEESE + belt
        equipment_room = not all((mouse.equipment.boots, mouse.equipment.belt,
                                  mouse.equipment.armor, mouse.equipment.cap))
        values = {'coins': p.coin_value if coin_room else 0,
                  'cheese': p.cheese_value * (1.5 if not mouse.pocket.cheese else 1)
                  if cheese_room else 0,
                  'bag': p.bag_value if coin_room or cheese_room or equipment_room else 0}

        exits = ctx.fields.sources('exit')
        route = ctx.fields.field('exit').route(mouse.position, 0) if exits else None

        near_exit = set()
        if route:
            field = ctx.fields.field('exit')
            for pos in ctx.coin_counts:
                onward = field.route(pos, 0)
                if onward and onward[0] <= speed * p.return_nearby_turns:
                    near_exit.add(pos)

        def pickup_value(kind, pos, value, chains):
            if kind == 'coins':
                count = min(coin_room, ctx.coin_counts.get(pos, 1))
                reward = value * chains.get(pos, count)
                if route:
                    # Prefer progress along a known shortest escape path.
                    toward = ctx.fields.field('exit').route(pos, 0)
                    progress = route[0] - toward[0] if toward else 0
                    if pos in near_exit and count < coin_room:
                        reward *= 0.6
                    else:
                        reward += value * 0.25 * max(-2, min(2, progress / speed))
                return reward
            return value

        dist, _ = ctx.local(mouse)
        unavailable = ctx.occupied | ctx.enemy_positions | ctx.danger
        state = ctx.mem.agent(mouse.id)
        for kind, value in values.items():
            if value <= 0:
                continue
            sources = ctx.fields.sources(kind) - unavailable
            valid = {pos for pos in sources if not state.blocked(('loot', pos), ctx.arena.turn_no)}
            chains = {}
            if kind == 'coins':
                chains = chain_values(ctx, mouse, dist, valid, coin_room, near_exit)
            found = False
            for pos in dist.keys() & valid:
                found = True
                reward = pickup_value(kind, pos, value, chains)
                if kind == 'coins' and dist[pos] > speed and chains:
                    reward /= 1 + 0.4 * (ceil(dist[pos] / speed) - 1)
                yield GoalCandidate(('loot', pos), pos, dist[pos] / speed, reward)
            if not found and valid:
                result = ctx.fields.field(kind).route(mouse.position, mouse.speed)
                if result and result[1] in valid:
                    d, goal, path = result
                    yield GoalCandidate(('loot', goal), goal, d / speed,
                                        pickup_value(kind, goal, value, chains), path)
