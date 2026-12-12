from core.config import MAX_COIN, MAX_CHEESE
from core.interfaces import GoalCandidate
from core.memory import RETURN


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
        def pickup_value(kind, pos, value):
            if kind == 'coins':
                return value * min(coin_room, ctx.coin_counts.get(pos, 1))
            return value

        dist, _ = ctx.local(mouse)
        unavailable = ctx.occupied | ctx.enemy_positions | ctx.danger
        state = ctx.mem.agent(mouse.id)
        for kind, value in values.items():
            if value <= 0:
                continue
            sources = ctx.fields.sources(kind) - unavailable
            valid = {pos for pos in sources if not state.blocked(('loot', pos), ctx.arena.turn_no)}
            found = False
            for pos in dist.keys() & valid:
                found = True
                yield GoalCandidate(('loot', pos), pos, dist[pos] / speed,
                                    pickup_value(kind, pos, value))
            if not found and valid:
                result = ctx.fields.field(kind).route(mouse.position, mouse.speed)
                if result and result[1] in valid:
                    d, goal, path = result
                    yield GoalCandidate(('loot', goal), goal, d / speed,
                                        pickup_value(kind, goal, value), path)
