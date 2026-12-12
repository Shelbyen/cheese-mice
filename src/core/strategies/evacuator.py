from core.memory import RETURN
from domain.models.action import Move


class Evacuator:
    """Override: мышь в режиме RETURN идёт к выходу."""

    def decide(self, ctx, mouse):
        if ctx.mem.modes.get(mouse.id) != RETURN:
            return None
        # The exit may be shared as a long-term goal, not as an endpoint.
        result = ctx.fields.field("exit").route(mouse.position, mouse.speed)
        if result is None:
            return None
        _, goal, path = result
        return Move(mice_id=mouse.id, path=path)
