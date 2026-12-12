from domain.models.action import Heal
from domain.models.arena_view import MouseState

MAX_HP = 100
CHEESE_HP = 50
BALL_DAMAGE = 75


def heal_action(mouse: MouseState, threatened=False) -> Heal | None:
    if not 0 < mouse.hp < MAX_HP or mouse.pocket.cheese <= 0:
        return None
    if threatened:
        if mouse.equipment.cap or mouse.hp > BALL_DAMAGE:
            return None
        count = (BALL_DAMAGE + 1 - mouse.hp + CHEESE_HP - 1) // CHEESE_HP
        if count <= mouse.pocket.cheese:
            return Heal(mice_id=mouse.id, count=count)
        return None
    if mouse.hp <= MAX_HP - CHEESE_HP:
        return Heal(mice_id=mouse.id, count=1)
    return None


class HealOverride:
    """Override: лечение сыром (обычное и экстренное под шаром)."""

    def prepare(self, ctx):
        pass

    def decide(self, ctx, mouse):
        return heal_action(mouse, threatened=mouse.position in ctx.danger)
