from core.strategies.overrides.combat import DIRS, hit_damage
from core.strategies.overrides.heal import CHEESE_HP, MAX_HP
from domain.models.action import Heal, Move, Turn
from domain.models.common import Coord


def incoming(ctx, mouse, position, ahead):
    """Confirmed open corridors, assuming observed enemies hold their pose."""
    if not mouse.pocket.coins or mouse.immunity_turns > ahead:
        return ()
    headings = []
    for enemy in ctx.arena.enemies:
        if enemy.hp <= 0 or enemy.dash_cooldown > ahead or enemy.facing not in DIRS:
            continue
        dx, dy = DIRS[enemy.facing]
        ox = position.x - enemy.position.x
        oy = position.y - enemy.position.y
        distance = ox * dx + oy * dy
        reach = ctx.params.dash_base_range + 2 * bool(enemy.equipment.boots)
        if enemy.pocket.cheese:
            reach += ctx.params.dash_boost_bonus
        # The target cell is appended to the dash but does not cost a step.
        if not 1 <= distance <= reach + 1 or (ox, oy) != (dx * distance, dy * distance):
            continue
        for i in range(1, distance):
            cell = Coord(enemy.position.x + i * dx, enemy.position.y + i * dy)
            if (cell not in ctx.map.free or cell in ctx.danger or cell in ctx.enemy_positions
                    or (cell in ctx.occupied and cell != mouse.position)):
                break
        else:
            headings.append(enemy.facing)
    return headings


def damage(headings, facing, armor):
    hits = [hit_damage(h, facing) for h in headings]
    # Use the worst possible ordering when armor absorbs one simultaneous hit.
    return sum(hits) - (min(hits) if armor and hits else 0)


class CarrierDefense:
    def prepare(self, ctx):
        pass

    def decide(self, ctx, mouse):
        if mouse.position in ctx.danger:
            return None
        headings = incoming(ctx, mouse, mouse.position, ahead=0)
        harm = damage(headings, mouse.facing, mouse.equipment.armor)
        if harm < mouse.hp:
            return None
        cheese = (harm - mouse.hp) // CHEESE_HP + 1
        if harm < MAX_HP and cheese <= mouse.pocket.cheese:
            return Heal(mouse.id, cheese)
        facing = min(DIRS, key=lambda f: damage(headings, f, mouse.equipment.armor))
        if damage(headings, facing, mouse.equipment.armor) < mouse.hp:
            return Turn(mouse.id, facing)
        return None


def protected_approach(ctx, mouse, move):
    """Keep the assigned landing cell and arrive facing a survivable direction."""
    if not move.path or not ctx.arena.enemies or not mouse.pocket.coins or ctx.turns_left <= 0:
        return move
    target = move.path[-1]
    if target in ctx.mem.exit_cells or target in ctx.danger:
        return move
    headings = incoming(ctx, mouse, target, ahead=1)
    if not headings:
        return move
    prev = move.path[-2] if len(move.path) > 1 else mouse.position
    last = (target.x - prev.x, target.y - prev.y)
    costs = {f: damage(headings, f, mouse.equipment.armor) for f in DIRS}
    if any(delta == last and costs[f] < mouse.hp for f, delta in DIRS.items()):
        return move
    dist, parents = ctx.local(mouse)
    options = []
    for facing, (dx, dy) in DIRS.items():
        before = Coord(target.x - dx, target.y - dy)
        if costs[facing] >= mouse.hp or dist.get(before, mouse.speed) >= mouse.speed:
            continue
        path = tuple(ctx.map.path_to(parents, mouse.position, before)) + (target,)
        options.append((costs[facing], len(path), facing, path))
    return Move(mouse.id, min(options)[3]) if options else move
