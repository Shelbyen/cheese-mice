import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from core.common_map import CommonMap
from core.strategy import Strategy
from core.strategies.goals.loot import LootGoalProvider
from core.context import TurnContext
from core.memory import Memory
from core.params import Params
from core.turn_fields import ALTERNATIVE_RANGE, TurnFields
from domain.models.arena_view import ArenaView, Bag, MouseState, Pocket
from domain.models.common import Coord, Direction


def mouse(name, x, y, speed=8, coins=0):
    return MouseState(name, Coord(x, y), Direction.RIGHT, 100, speed,
                      pocket=Pocket(coins=coins))


def grid(width=20, height=20, walls=()):
    m = CommonMap()
    m.set_size((width, height))
    cells = tuple(Coord(x, y) for x in range(width)
                  for y in range(height) if Coord(x, y) not in walls)
    m.update(cells, walls)
    return m


def arena(mice, **kwargs):
    return ArenaView('r1', 1, 1.5, size=(20, 20), mice=mice, **kwargs)


class FieldTests(unittest.TestCase):
    def test_multi_source_matches_forward_bfs(self):
        game_map = grid(walls=(Coord(3, 2), Coord(3, 3)))
        goals = {Coord(7, 3), Coord(1, 12), Coord(18, 19)}
        starts = {Coord(1, 3), Coord(16, 16), Coord(10, 4)}
        field = game_map.distance_field(goals, starts)
        for start in starts:
            with self.subTest(start=start):
                forward, _ = game_map.bfs(start)
                distance, goal, path = field.route(start, 100)
                self.assertEqual(distance, min(forward[g] for g in goals))
                self.assertEqual(len(path), distance)
                self.assertIn(goal, goals)
                self.assertEqual(path[-1], goal)
                for a, b in zip((start,) + path, path):
                    self.assertEqual(abs(a.x-b.x) + abs(a.y-b.y), 1)
                    self.assertIn(b, game_map.free)
                self.assertEqual(field.route(start, 2)[2], path[:2])

    def test_unreachable_and_early_stop(self):
        game_map = grid(walls=tuple(Coord(10, y) for y in range(20)))
        start, goal = Coord(0, 0), Coord(1, 0)
        field = game_map.distance_field({goal}, {start})
        self.assertLess(len(field.nodes), len(game_map.free))
        field = game_map.distance_field({goal}, {Coord(19, 0)})
        self.assertIsNone(field.route(Coord(19, 0), 8))
        self.assertEqual(len(field.nodes), 200)

    def test_incremental_frontier_and_wall_updates(self):
        m = CommonMap()
        m.set_size((3, 2))
        a, b = Coord(0, 0), Coord(1, 0)
        m.update((a,), ())
        self.assertEqual(m.frontier(), {a})
        m.update((b,), (Coord(0, 1),))
        self.assertEqual(m.frontier(), {b})
        self.assertEqual(m.adjacent(a), (b,))
        m.update((), (b,))
        self.assertEqual(m.frontier(), set())
        self.assertEqual(m.adjacent(a), ())
        m.update((b,), ())
        self.assertNotIn(b, m.free)

    def test_full_map_edges_are_not_frontier(self):
        m = grid()
        self.assertFalse(m.frontier())
        m.set_size((21, 20))
        self.assertEqual(m.frontier(), {Coord(19, y) for y in range(20)})

    def test_fields_shared_by_seven_mice(self):
        m = grid()
        mice = tuple(mouse(str(i), 1, i+1) for i in range(7))
        coins = tuple(Coord(9, i+1) for i in range(7))
        state = arena(mice, coins=coins)
        with patch.object(m, 'distance_field', wraps=m.distance_field) as calc:
            with patch.object(m, 'bfs', wraps=m.bfs) as bfs:
                moves = Strategy(m).action(state)
        # монеты рядом: цели берутся из ограниченного BFS (по одному на мышь),
        # глобальные поля не нужны
        self.assertLessEqual(calc.call_count, 1)
        self.assertLessEqual(bfs.call_count, len(mice))
        self.assertEqual(len(moves), 7)
        self.assertEqual({a.path[-1] for a in moves}, set(coins))

    def test_taken_target_alternative_uses_bounded_bfs(self):
        m = grid()
        mice = (mouse('a', 1, 1), mouse('b', 1, 2))
        state = arena(mice, coins=(Coord(2, 1), Coord(6, 2)))
        fields = TurnFields(m, state)
        taken = {Coord(2, 1)}
        with patch.object(m, 'bfs', wraps=m.bfs) as bfs:
            result = fields.pick('coins', mice[1], taken)
            self.assertEqual(result[1], Coord(6, 2))
            self.assertEqual(fields.pick('coins', mice[1], taken), result)
            bfs.assert_called_once_with(mice[1].position,
                                        max_depth=ALTERNATIVE_RANGE)

    def test_bag_position_and_inventory(self):
        m = grid()
        agent = mouse('a', 1, 1, coins=5)
        state = arena((agent,), coins=(Coord(2, 1),),
                      bags=(Bag(Coord(1, 2), cheese=1),))
        mem = Memory(Params())
        mem.update(state, m)
        ctx = TurnContext(state, mem, TurnFields(m, state, mem))
        goals = list(LootGoalProvider().candidates(ctx, agent))
        self.assertEqual({g.pos for g in goals}, {Coord(1, 2)})

    def test_exit_field_available(self):
        m = grid()
        agent = mouse('a', 1, 1, speed=3)
        state = arena((agent,), evacuation_cells=(Coord(10, 1),))
        fields = TurnFields(m, state)
        result = fields.pick('exit', agent, set())
        self.assertEqual(result, (9, Coord(10, 1),
                                 (Coord(2, 1), Coord(3, 1), Coord(4, 1))))

    def test_resource_range_is_bounded(self):
        m = grid(120, 2)
        agent = mouse('a', 1, 1)
        state = ArenaView('r1', 1, 1.5, size=(120, 2), mice=(agent,),
                          coins=(Coord(110, 1),))
        self.assertIsNone(TurnFields(m, state).pick('coins', agent, set()))

    def test_field_is_rebuilt_per_turn(self):
        m = grid()
        agent = mouse('a', 1, 1)
        strategy = Strategy(m)
        seen = tuple(m.free)        # клетки видны -> исчезнувшая монета забывается
        first = strategy.action(arena((agent,), cells=seen, coins=(Coord(2, 1),)))
        second = strategy.action(arena((agent,), cells=seen, coins=(Coord(1, 2),)))
        self.assertEqual(first[0].path, (Coord(2, 1),))
        self.assertEqual(second[0].path, (Coord(1, 2),))


if __name__ == '__main__':
    unittest.main()
