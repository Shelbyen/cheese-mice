from core.interfaces import GoalCandidate
from core.memory import RETURN


class ExitGoalProvider:
    """Shared exit as a long-term goal; landing cells remain exclusive."""

    def candidates(self, ctx, mouse):
        if ctx.mem.agent(mouse.id).mode != RETURN or not ctx.fields.sources('exit'):
            return
        result = ctx.fields.field('exit').route(mouse.position, mouse.speed)
        if result is None:
            return
        d, goal, path = result
        # Each returning mouse may choose this strategic goal. The safety
        # filter reserves distinct endpoints and queues at a narrow exit.
        yield GoalCandidate(('exit', mouse.id), goal, d / max(1, mouse.speed),
                            10000.0, path)
