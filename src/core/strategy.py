from __future__ import annotations

from core.assignment import Assigner
from core.context import TurnContext
from core.interfaces import GoalProvider, Override, PathFilter
from core.memory import Memory
from core.modes import update_modes
from core.params import Params
from core.strategies.filters.safety import SafetyPathFilter
from core.strategies.goals.exit import ExitGoalProvider
from core.strategies.goals.frontier import FrontierGoalProvider
from core.strategies.goals.loot import LootGoalProvider
from core.strategies.overrides.combat import CombatOverride
from core.strategies.overrides.defense import CarrierDefense, protected_approach
from core.strategies.overrides.heal import HealOverride
from core.turn_fields import TurnFields
from domain.models.action import Dash, MiceAction, Move
from domain.models.arena_view import ArenaView


class Strategy:
    """Memory -> modes -> overrides -> goals -> assignment -> filters."""

    def __init__(self, game_map, params: Params | None = None):
        self.map = game_map
        self.mem = Memory(params or Params())
        self.overrides: list[Override] = [CarrierDefense(), HealOverride(), CombatOverride()]
        self.providers: list[GoalProvider] = [ExitGoalProvider(), LootGoalProvider(), FrontierGoalProvider()]
        self.assigner = Assigner()
        self.filters: list[PathFilter] = [SafetyPathFilter(game_map)]

    def action(self, arena: ArenaView) -> list[MiceAction]:
        self.map.set_size(arena.size)
        self.map.update(arena.cells, arena.walls)
        self.mem.update(arena, self.map)
        ctx = TurnContext(arena, self.mem, TurnFields(self.map, arena, self.mem))
        for layer in self.filters:
            layer.prepare(ctx)
        update_modes(ctx)

        actions = {}
        free = list(arena.mice)
        # Resolve one override layer for all mice before the next.
        for layer in self.overrides:
            layer.prepare(ctx)
            remaining = []
            for mouse in free:
                action = layer.decide(ctx, mouse)
                if action is None:
                    remaining.append(mouse)
                    continue
                if isinstance(action, Move):
                    for path_filter in self.filters:
                        action = path_filter.apply(ctx, mouse, action)
                actions[mouse.id] = action
                self._reserve(ctx, mouse, action)
            free = remaining

        plan = self.assigner.solve(ctx, free, self.providers)
        # Carriers and valuable targets get first choice of landing cells.
        free.sort(key=lambda m: (m.id not in plan,
                                 -plan[m.id].value if m.id in plan else 0,
                                 -m.pocket.coins, m.id))
        for mouse in free:
            goal = plan.get(mouse.id)
            move = Move(mouse.id, (goal.path or ()) if goal else ())
            for layer in self.filters:
                move = layer.apply(ctx, mouse, move)
            move = protected_approach(ctx, mouse, move)
            actions[mouse.id] = move
            self._reserve(ctx, mouse, move)
        self.mem.remember(arena, actions, plan)
        return [actions[m.id] for m in arena.mice]

    @staticmethod
    def _reserve(ctx, mouse, action):
        if isinstance(action, Move) and action.path:
            ctx.endpoints.add(action.path[-1])
        elif isinstance(action, Dash) and len(action.path) > 1:
            ctx.endpoints.add(action.path[-2])
        else:
            ctx.endpoints.add(mouse.position)
