from typing import List

from core.strategies.ball_avoidance import BallAvoidance
from core.strategies.explorer import Explorer
from core.strategies.healer import heal_action
from core.strategies.resource_collector import ResourceCollector
from core.turn_fields import TurnFields
from domain.models.action import MiceAction
from domain.models.arena_view import ArenaView


class Strategy:
    def __init__(self, game_map):
        self.map = game_map
        self.explorer = Explorer(game_map)
        self.resource_collector: ResourceCollector = ResourceCollector(game_map)
        self.ball_avoidance = BallAvoidance(game_map)

    def action(self, arena_view: ArenaView) -> List[MiceAction]:
        taken, actions = set(), []
        fields = TurnFields(self.map, arena_view)
        danger = self.ball_avoidance.danger_cells(arena_view)
        occupied = {mouse.position for mouse in arena_view.mice}
        endpoints = set()
        for mouse in arena_view.mice:
            threatened = mouse.position in danger
            heal = heal_action(mouse, threatened=threatened)
            if heal is not None:
                actions.append(heal)
                endpoints.add(mouse.position)
                continue
            previous_taken = taken.copy()
            moves = self.resource_collector.action(
                arena_view, mouse, taken, fields)
            if not moves.path:
                moves = self.explorer.action(arena_view, mouse, taken, fields)
            reserved = (occupied - {mouse.position}) | endpoints
            safe_move = self.ball_avoidance.adjust(
                mouse, moves, danger, reserved)
            if safe_move != moves:
                taken.intersection_update(previous_taken)
                if safe_move.path:
                    taken.add(safe_move.path[-1])
            endpoints.add(safe_move.path[-1] if safe_move.path
                          else mouse.position)
            actions.append(safe_move)
        return actions
