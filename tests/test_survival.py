import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from core.common_map import CommonMap
from core.strategies.filters.safety import BallAvoidance
from core.strategies.overrides.heal import heal_action
from core.strategy import Strategy
from domain.models.action import Heal, Move
from domain.models.arena_view import ArenaView, Equipment, MouseState, Pocket
from domain.models.arena_view import VisibleTrap
from domain.models.common import Coord, Direction


def mouse(pos=Coord(2, 1), hp=100, cheese=0, cap=0, speed=8):
    return MouseState('m1', pos, Direction.DOWN, hp, speed,
                      equipment=Equipment(cap=cap), pocket=Pocket(cheese))


def board(traps=(), mice=(), walls=(), coins=(), size=(12, 12)):
    cells = tuple(Coord(x, y) for x in range(size[0])
                  for y in range(size[1]) if Coord(x, y) not in walls)
    arena = ArenaView('r1', 1, 1.5, size=size, cells=cells, walls=walls,
                      traps=traps, mice=mice, coins=coins)
    game_map = CommonMap()
    game_map.update(cells, walls)
    return arena, game_map


class SurvivalTests(unittest.TestCase):
    def test_normal_healing(self):
        self.assertEqual(heal_action(mouse(hp=50, cheese=2)), Heal('m1', 1))
        self.assertIsNone(heal_action(mouse(hp=51, cheese=2)))
        self.assertIsNone(heal_action(mouse(hp=20)))
        self.assertIsNone(heal_action(mouse(hp=100, cheese=2)))

    def test_emergency_healing(self):
        self.assertEqual(heal_action(mouse(hp=20, cheese=2), True),
                         Heal('m1', 2))
        self.assertEqual(heal_action(mouse(hp=75, cheese=1), True),
                         Heal('m1', 1))
        self.assertIsNone(heal_action(mouse(hp=20, cheese=1), True))
        self.assertIsNone(heal_action(mouse(hp=20, cheese=2, cap=1), True))

    def test_straight_ball_path(self):
        ball = VisibleTrap(Coord(1, 2), facing=Direction.RIGHT)
        arena, game_map = board(traps=(ball,))
        danger = BallAvoidance(game_map).danger_cells(arena)
        self.assertEqual(danger, {Coord(x, 2) for x in range(1, 8)})

    def test_bounce(self):
        ball = VisibleTrap(Coord(5, 2), facing=Direction.RIGHT)
        arena, game_map = board(traps=(ball,), walls=(Coord(7, 2),))
        danger = BallAvoidance(game_map).danger_cells(arena)
        self.assertIn(Coord(1, 2), danger)
        self.assertIn(Coord(6, 2), danger)
        self.assertNotIn(Coord(7, 2), danger)
        self.assertNotIn(Coord(8, 2), danger)

    def test_unknown_direction_and_hidden_wall(self):
        ball = VisibleTrap(Coord(5, 5), facing=Direction.UNKNOWN)
        arena, game_map = board(traps=(ball,))
        danger = BallAvoidance(game_map).danger_cells(arena)
        for pos in (Coord(5, 4), Coord(5, 6), Coord(4, 5), Coord(6, 5)):
            self.assertIn(pos, danger)
        arena = ArenaView('r1', 1, 1.5, size=(12, 12),
                          traps=(VisibleTrap(Coord(5, 5),
                                             facing=Direction.RIGHT),))
        danger = BallAvoidance(CommonMap()).danger_cells(arena)
        self.assertIn(Coord(4, 5), danger)
        self.assertIn(Coord(6, 5), danger)

    def test_inactive_and_stationary_traps_ignored(self):
        traps = (VisibleTrap(Coord(2, 2), active=False),
                 VisibleTrap(Coord(3, 3), type='hatch'))
        arena, game_map = board(traps=traps)
        self.assertEqual(BallAvoidance(game_map).danger_cells(arena), set())

    def test_safe_move_unchanged(self):
        _, game_map = board()
        m = mouse()
        move = Move('m1', (Coord(3, 1), Coord(4, 1)))
        self.assertEqual(BallAvoidance(game_map).adjust(
            m, move, {Coord(2, 2)}, set()), move)

    def test_crossing_route_replaced(self):
        _, game_map = board()
        m = mouse(speed=3)
        move = Move('m1', (Coord(2, 2), Coord(2, 3)))
        danger = {Coord(x, 2) for x in range(12)}
        reserved = {Coord(3, 1)}
        new = BallAvoidance(game_map).adjust(m, move, danger, reserved)
        self.assertTrue(new.path)
        self.assertLessEqual(len(new.path), m.speed)
        self.assertFalse(set(new.path) & danger)
        self.assertNotIn(new.path[-1], reserved)
        for a, b in zip((m.position,) + new.path, new.path):
            self.assertEqual(abs(a.x - b.x) + abs(a.y - b.y), 1)

    def test_escape_from_danger(self):
        _, game_map = board()
        m = mouse(pos=Coord(2, 2))
        danger = {Coord(x, 2) for x in range(12)}
        move = BallAvoidance(game_map).adjust(m, Move('m1', ()), danger, set())
        self.assertTrue(move.path)
        self.assertFalse(set(move.path) & danger)

    def test_no_safe_path_wait(self):
        game_map = CommonMap()
        game_map.update((Coord(1, 1), Coord(1, 2)), ())
        m = mouse(pos=Coord(1, 1))
        action = BallAvoidance(game_map).adjust(
            m, Move('m1', (Coord(1, 2),)), {Coord(1, 2)}, set())
        self.assertEqual(action, Move('m1', ()))

    def test_strategy_heals_before_collecting(self):
        m = mouse(hp=45, cheese=1)
        arena, game_map = board(mice=(m,), coins=(Coord(3, 1),))
        self.assertEqual(Strategy(game_map).action(arena), [Heal('m1', 1)])

    def test_strategy_avoids_ball(self):
        m = mouse(speed=4)
        ball = VisibleTrap(Coord(1, 2), facing=Direction.RIGHT)
        arena, game_map = board(traps=(ball,), mice=(m,),
                                coins=(Coord(2, 3),))
        action = Strategy(game_map).action(arena)[0]
        danger = BallAvoidance(game_map).danger_cells(arena)
        self.assertIsInstance(action, Move)
        self.assertFalse(set(action.path) & danger)


if __name__ == '__main__':
    unittest.main()
