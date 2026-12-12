from __future__ import annotations

from typing import List

from core.assignment import Assigner, path_for
from core.context import Ctx
from core.memory import Memory
from core.modes import update_modes
from core.params import Params
from core.strategies.ball_avoidance import BallFilter
from core.strategies.endpoint_filter import EndpointFilter
from core.strategies.evacuator import Evacuator
from core.strategies.fighter import Fighter
from core.strategies.frontier_goals import FrontierGoals
from core.strategies.healer import Healer
from core.strategies.item_goals import ItemGoals
from core.turn_fields import TurnFields
from domain.models.action import Dash, MiceAction, Move
from domain.models.arena_view import ArenaView
from domain.models.common import Coord


class Strategy:
    """Конвейер хода. Порядок списков = приоритет."""

    def __init__(self, game_map, params: Params | None = None):
        self.map = game_map
        self.params = params or Params()
        self.mem = Memory(self.params)
        self.overrides = [Healer(), Evacuator(), Fighter()]   # кто решает мышь целиком
        self.frontier_goals = FrontierGoals()
        self.providers = [ItemGoals(), self.frontier_goals]  # откуда берутся цели
        self.assigner = Assigner()
        self.filters = [BallFilter(game_map), EndpointFilter()]  # правят путь

    def _filter(self, ctx, mouse, move: Move) -> Move:
        for f in self.filters:
            move = f.apply(ctx, mouse, move)
        return move

    def action(self, arena: ArenaView) -> List[MiceAction]:
        self.mem.update(arena, self.map)
        fields = TurnFields(self.map, arena, self.mem)
        size = arena.size
        center = Coord(size[0] // 2, size[1] // 2) if all(size) else None
        if self.mem.exit_cells:
            exits = self.mem.exit_cells
            center = Coord(sum(c.x for c in exits) // len(exits),
                           sum(c.y for c in exits) // len(exits))
        ctx = Ctx(arena=arena, map=self.map, mem=self.mem, params=self.params,
                  fields=fields, center=center,
                  turns_left=self.mem.turns_left(arena))
        for f in self.filters:
            f.prepare(ctx)
        update_modes(ctx)

        actions: dict = {}
        free = []
        # Overrides with a team-wide plan reserve their endpoints first.
        for override in self.overrides:
            prepare = getattr(override, "prepare", None)
            if prepare is not None:
                prepare(ctx)
        for mouse in arena.mice:
            for override in self.overrides:
                act = override.decide(ctx, mouse)
                if act is None:
                    continue
                if isinstance(act, Move):
                    act = self._filter(ctx, mouse, act)
                actions[mouse.id] = act
                self._reserve(ctx, mouse, act)
                break
            else:
                free.append(mouse)

        plan = self.assigner.solve(ctx, free, self.providers)
        goals, keys = {}, {}
        for mouse in free:
            cand = plan.get(mouse.id)
            if cand is None:
                # More mice than frontier clusters: share a distant objective,
                # but reserve a distinct landing cell for the current turn.
                cand = min(self.frontier_goals.candidates(ctx, mouse),
                           key=lambda c: (c.turns - c.value, c.pos.x, c.pos.y),
                           default=None)
            move = Move(mouse.id, path_for(ctx, mouse, cand) if cand else ())
            move = self._filter(ctx, mouse, move)
            actions[mouse.id] = move
            self._reserve(ctx, mouse, move)
            if cand:
                goals[mouse.id], keys[mouse.id] = cand.pos, cand.key

        self.mem.remember(arena, actions, goals, keys)
        return [actions[m.id] for m in arena.mice]

    @staticmethod
    def _reserve(ctx, mouse, act):
        if isinstance(act, Move) and act.path:
            ctx.endpoints.add(act.path[-1])
        elif isinstance(act, Dash):
            ctx.endpoints.add(act.path[-2] if len(act.path) > 1
                              else mouse.position)
        else:
            ctx.endpoints.add(mouse.position)
