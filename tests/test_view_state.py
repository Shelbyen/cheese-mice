import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from presentation.state import ArenaState, resources, point
from presentation.demo import demo_frame


def arena(turn=1, round_id='r1', **kw):
    return {'roundId': round_id, 'turnNo': turn, **kw}


class StateTests(unittest.TestCase):
    def test_resource_formats(self):
        self.assertEqual(resources([[1, 2], [1, 2], [3, 4, 5]]),
                         {(1, 2): 2, (3, 4): 5})
        self.assertIsNone(point({'position': None}))

    def test_visibility_and_round_reset(self):
        s = ArenaState();
        s.update(arena(cells=[[1, 2]], walls=[[2, 2]], coins=[[1, 2]]))
        s.update(arena(2, cells=[[3, 4]]))
        self.assertEqual(s.floor, {(1, 2), (3, 4)})
        self.assertEqual(s.visible, {(3, 4)})
        self.assertEqual(s.coins, {})
        self.assertEqual(s.walls, {(2, 2)})
        s.update(arena(1, 'r2', cells=[[9, 9]]))
        self.assertEqual(s.floor, {(9, 9)})
        self.assertEqual(s.walls, set())

    def test_wall_overrides_floor_and_latest_observation(self):
        s = ArenaState();
        s.update(arena(cells=[[1, 2]], walls=[[1, 2]]))
        self.assertNotIn((1, 2), s.floor)
        s.update(arena(2, cells=[[1, 2]]))
        self.assertIn((1, 2), s.floor)
        self.assertNotIn((1, 2), s.walls)

    def test_routes_stale_and_trails(self):
        s = ArenaState();
        s.update(arena(mice=[{'id': 'm', 'position': [1, 2]}]),
                 [{'id': 'm', 'path': [[2, 2]]}])
        self.assertIn('m', s.routes)
        s.update(arena(2, mice=[{'id': 'm', 'position': [2, 2]}]))
        self.assertEqual(list(s.trails['m']), [(1, 2), (2, 2)])
        self.assertEqual(s.routes, {})
        self.assertFalse(s.set_commands(
            {'roundId': 'r1', 'turnNo': 1, 'mice': [{'id': 'm'}]}))
        self.assertFalse(s.update(arena(1)))

    def test_restored_memory_survives_next_snapshot(self):
        s = ArenaState()
        s.update(arena(size=[20, 20], cells=[[1, 1]]))
        s.restore_memory(
            floor={(1, 1), (5, 5)},
            walls={(6, 6)},
            exits={(10, 10)},
        )

        s.update(arena(2, size=[20, 20], cells=[[2, 2]]))

        self.assertEqual(s.floor, {(1, 1), (2, 2), (5, 5)})
        self.assertEqual(s.walls, {(6, 6)})
        self.assertEqual(s.exit_cells, {(10, 10)})

    def test_demo_frames(self):
        s = ArenaState()
        for turn in range(20):
            a, c = demo_frame(turn);
            s.update(a, c, (27, 27))
            self.assertEqual(len(s.mice), 5)
            self.assertEqual(len(s.routes), 5)
            self.assertIsNotNone(s.bounds())

    def test_empty_and_overlap(self):
        s = ArenaState();
        s.update(arena(mice=[{'id': 'a', 'position': [0, 0]},
                             {'id': 'b', 'position': [0, 0]}]))
        self.assertEqual(s.numbers, {'a': 1, 'b': 2})
        s.update(arena(2, mice=[{'id': 'b', 'position': [0, 0]}]))
        self.assertEqual(s.numbers, {'b': 2})
        s.update(arena(3))
        self.assertEqual(s.numbers, {})
        self.assertEqual(s.trails, {})


if __name__ == '__main__': unittest.main()
