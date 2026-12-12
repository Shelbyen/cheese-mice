from core.interfaces import Cand
from core.memory import RETURN
from core.strategies.resource_collector import FreeType, mouse_full

KINDS = (("coins", FreeType.COIN), ("cheese", FreeType.CHEESE), ("bag", FreeType.BAG))


class ItemGoals:
    """Монеты, сыр, мешки/экипировка (с учётом памяти и вместимости)."""

    @staticmethod
    def value(ctx, mouse, name):
        p = ctx.params
        if name == "coins":
            return p.coin_value
        if name == "cheese":
            return p.cheese_value * (1.5 if mouse.pocket.cheese == 0 else 1.0)
        return p.bag_value

    def candidates(self, ctx, mouse):
        if ctx.mem.modes.get(mouse.id) == RETURN:
            return
        speed = max(1, mouse.speed)
        dist, _ = ctx.local(mouse)
        for name, kind in KINDS:
            if mouse_full(mouse, kind) and (name != "bag" or (
                    mouse_full(mouse, FreeType.COIN)
                    and mouse_full(mouse, FreeType.CHEESE))):
                continue
            sources = ctx.fields.sources(name)
            if not sources:
                continue
            value = self.value(ctx, mouse, name)
            found = False
            for cell in dist.keys() & sources:
                if dist[cell] == 0:
                    continue
                found = True
                yield Cand(("item", cell), cell, dist[cell] / speed, value)
            if not found:                          # далёкие: глобальное поле
                res = ctx.fields.pick(name, mouse, set())
                if res is not None:
                    d, goal, path = res
                    yield Cand(("item", goal), goal, d / speed, value, path)
