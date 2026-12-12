from core.strategies.abstract_strategy import AbstractStrategy
from domain.models.action import MiceAction, Move


class Explorer(AbstractStrategy):
    def __init__(self, game_map):
        self.map = game_map

    def action(self, arena_view, mouse, taken: set) -> MiceAction:
        dist, prev = self.map.bfs(mouse.position)
        goals = [c for c in self.map.frontier()
                 if c in dist and c != mouse.position and c not in taken]
        if not goals:
            return Move(mice_id=mouse.id, path=())
        goal = min(goals, key=lambda c: dist[c])
        taken.add(goal)
        all_path = self.map.path_to(prev, mouse.position, goal)
        return Move(mice_id=mouse.id, path=tuple(all_path[:mouse.speed]))
