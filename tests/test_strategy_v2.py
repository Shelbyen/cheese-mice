import itertools
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from core.assignment import hungarian
from core.common_map import CommonMap
from core.memory import Memory, RETURN
from core.interfaces import GoalCandidate
from core.params import Params
from core.strategies.overrides.combat import BACK, FRONT, SIDE, hit_damage
from core.strategy import Strategy
from domain.models.action import Dash, Move
from domain.models.arena_view import (ArenaView, EnemyMouse, Equipment,
                                      MouseState, MoveReport, Pocket,
                                      MoveActionType, StopReason)
from domain.models.common import Coord, Direction


def grid(w=30, h=30):
    m = CommonMap()
    m.set_size((w, h))
    m.update(tuple(Coord(x, y) for x in range(w) for y in range(h)), ())
    return m


def mouse(i, x, y, face=Direction.RIGHT, coins=0, hp=100, speed=5, **kw):
    return MouseState(str(i), Coord(x, y), face, hp, speed,
                      pocket=Pocket(coins=coins), **kw)


def arena(mice, turn=1, size=(30, 30), **kw):
    return ArenaView('r', turn, 1.5, size=size, mice=tuple(mice), **kw)


class HungarianTests(unittest.TestCase):
    def test_matches_bruteforce(self):
        rnd = random.Random(1)
        for _ in range(60):
            n = rnd.randint(1, 5)
            m = rnd.randint(n, 7)
            a = [[rnd.uniform(-5, 20) for _ in range(m)] for _ in range(n)]
            got = hungarian(a)
            self.assertEqual(len(set(got)), n)
            best = min(sum(a[i][c[i]] for i in range(n))
                       for c in itertools.permutations(range(m), n))
            self.assertAlmostEqual(sum(a[i][got[i]] for i in range(n)), best)


class AssignmentTests(unittest.TestCase):
    def test_two_mice_two_coins_no_conflict(self):
        g = grid()
        a, b = mouse('a', 5, 5), mouse('b', 5, 6)
        st = Strategy(g)
        acts = st.action(arena([a, b], coins=(Coord(8, 5), Coord(8, 6))))
        ends = {x.path[-1] for x in acts}
        self.assertEqual(ends, {Coord(8, 5), Coord(8, 6)})

    def test_global_optimum_beats_greedy(self):
        # a (x=6) жадно взял бы ближнюю правую монету, оставив b дальнюю левую.
        g = grid(12, 3)
        a, b = mouse('a', 6, 1, speed=8), mouse('b', 8, 1, speed=8)
        acts = Strategy(g).action(arena([a, b], size=(12, 3),
                                        coins=(Coord(0, 1), Coord(10, 1))))
        self.assertEqual(acts[0].path[-1], Coord(0, 1))
        self.assertEqual(acts[1].path[-1], Coord(10, 1))

    def test_explorers_spread(self):
        g = CommonMap()
        g.set_size((60, 60))
        cells = tuple(Coord(x, y) for x in range(10, 20) for y in range(10, 20))
        g.update(cells, ())
        a, b = mouse('a', 15, 15), mouse('b', 15, 16)
        acts = Strategy(g).action(arena([a, b], size=(60, 60), cells=cells))
        self.assertNotEqual(acts[0].path[-1], acts[1].path[-1])


class ModeTests(unittest.TestCase):
    def test_full_pockets_return_to_exit(self):
        g = grid()
        st = Strategy(g)
        m = mouse('a', 2, 2, coins=5)
        acts = st.action(arena([m], evacuation_cells=(Coord(20, 2),)))
        self.assertEqual(st.mem.agent('a').mode, RETURN)
        self.assertEqual(acts[0].path, tuple(Coord(x, 2) for x in range(3, 8)))

    def test_late_return_even_without_coins(self):
        g = grid()
        st = Strategy(g, Params(round_turns=5, return_margin=2))
        m = mouse('a', 2, 2)
        st.action(arena([m], turn=1, evacuation_cells=(Coord(20, 2),)))
        self.assertEqual(st.mem.agent('a').mode, RETURN)

    def test_not_late_stays_exploring(self):
        g = grid()
        st = Strategy(g)
        st.action(arena([mouse('a', 2, 2, coins=1)], evacuation_cells=(Coord(20, 2),)))
        self.assertNotEqual(st.mem.agent('a').mode, RETURN)


class MemoryTests(unittest.TestCase):
    def test_remembers_item_out_of_sight_and_forgets_when_gone(self):
        g = grid()
        mem = Memory(Params())
        m = mouse('a', 1, 1)
        mem.update(arena([m], coins=(Coord(9, 9),), cells=(Coord(1, 1),)), g)
        mem.update(arena([m], cells=(Coord(1, 1),)), g)            # вне обзора
        self.assertIn(Coord(9, 9), mem.items['coins'])
        mem.update(arena([m], cells=(Coord(1, 1), Coord(9, 9))), g)  # видна и пуста
        self.assertNotIn(Coord(9, 9), mem.items['coins'])

    def test_trap_and_spawn_become_walls(self):
        g = grid()
        mem = Memory(Params())
        m = mouse('a', 5, 5)
        mem.update(arena([m]), g)
        mem.remember(arena([m]), {'a': Move('a', (Coord(6, 5), Coord(7, 5)))}, {})
        rep = MoveReport('a', MoveActionType.MOVE, 2, 1, False, True,
                         Coord(6, 5), Direction.RIGHT, StopReason.SPAWN)
        mem.update(arena([m], turn=2, moves=(rep,)), g)
        self.assertIn(Coord(7, 5), g.walls)

    def test_dead_frontier_when_arrived(self):
        g = CommonMap()
        g.set_size((10, 10))
        g.update((Coord(1, 1), Coord(2, 1)), ())
        mem = Memory(Params())
        m = mouse('a', 2, 1)
        before = mouse('a', 1, 1)
        prior = arena([before], size=(10, 10))
        mem.update(prior, g)
        goal = GoalCandidate(('frontier', (0, 0)), m.position, 1, 1)
        mem.remember(prior, {'a': Move('a', (m.position,))}, {'a': goal})
        mem.update(arena([m], turn=2, size=(10, 10)), g)
        self.assertIn(Coord(2, 1), mem.dead_frontier)


class FighterTests(unittest.TestCase):
    def test_damage_sides(self):
        self.assertEqual(hit_damage(Direction.RIGHT, Direction.RIGHT), BACK)
        self.assertEqual(hit_damage(Direction.RIGHT, Direction.LEFT), FRONT)
        self.assertEqual(hit_damage(Direction.RIGHT, Direction.UP), SIDE)

    def _enemy(self, x, y, face, coins=3, hp=50, **kw):
        return EnemyMouse('e', 't', Coord(x, y), face, hp, 5,
                          pocket=Pocket(coins=coins), seen_by=('a',), **kw)

    def test_dash_from_behind(self):
        g = grid()
        a = mouse('a', 2, 5, face=Direction.RIGHT)
        e = self._enemy(9, 5, Direction.RIGHT)          # смотрит так же -> спина
        acts = Strategy(g).action(arena([a], enemies=(e,)))
        d = acts[0]
        self.assertIsInstance(d, Dash)
        self.assertEqual(d.target_id, 'e')
        self.assertEqual(d.path[-1], Coord(9, 5))
        self.assertEqual(d.path[-2], Coord(8, 5))
        steps = d.path[:-1]
        prev = a.position
        for c in steps:
            self.assertEqual(abs(c.x - prev.x) + abs(c.y - prev.y), 1)
            prev = c
        self.assertLessEqual(len(steps), 11)

    def test_no_attack_when_cannot_kill(self):
        g = grid()
        a = mouse('a', 2, 5)
        e = self._enemy(9, 5, Direction.RIGHT, coins=5, hp=100)   # одним ударом не убить
        self.assertNotIsInstance(Strategy(g).action(arena([a], enemies=(e,)))[0], Dash)

    def test_no_attack_on_armored_or_immune(self):
        g = grid()
        a = mouse('a', 2, 5)
        armored = self._enemy(9, 5, Direction.RIGHT, equipment=Equipment(armor=1))
        immune = self._enemy(9, 5, Direction.RIGHT, immunity_turns=3)
        for e in (armored, immune):
            self.assertNotIsInstance(Strategy(g).action(arena([a], enemies=(e,)))[0], Dash)

    def test_two_mice_focus_to_kill(self):
        g = grid()
        a, b = mouse('a', 2, 5), mouse('b', 9, 8, face=Direction.UP)
        e = EnemyMouse('e', 't', Coord(9, 5), Direction.UP, 60, 5,
                       pocket=Pocket(coins=3), seen_by=('a', 'b'))
        acts = Strategy(g).action(arena([a, b], enemies=(e,)))
        self.assertTrue(all(isinstance(x, Dash) for x in acts))

    def test_group_not_risked_for_poor_enemy(self):
        g = grid()
        a, b = mouse('a', 2, 5), mouse('b', 9, 8, face=Direction.UP)
        e = EnemyMouse('e', 't', Coord(9, 5), Direction.UP, 60, 5,
                       pocket=Pocket(coins=0), seen_by=('a', 'b'))
        acts = Strategy(g).action(arena([a, b], enemies=(e,)))
        self.assertFalse(any(isinstance(x, Dash) for x in acts))


class ParamsTests(unittest.TestCase):
    def test_load_ignores_unknown_and_roundtrips(self):
        import tempfile, os, json
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'p.json')
            with open(path, 'w') as f:
                json.dump({'coin_value': 7, 'bogus': 1}, f)
            self.assertEqual(Params.load(path).coin_value, 7)
            self.assertEqual(Params.load(os.path.join(d, 'none.json')), Params())


if __name__ == '__main__':
    unittest.main()
