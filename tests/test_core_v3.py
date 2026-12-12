import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from core.assignment import hungarian
from core.context import TurnContext
from core.interfaces import GoalCandidate
from core.memory import Memory
from core.params import Params
from core.strategies.goals.loot import LootGoalProvider
from core.strategy import Strategy
from core.turn_fields import TurnFields
from domain.models.action import Move
from domain.models.arena_view import Bag, VisibleTrap
from domain.models.common import Coord, Direction
from test_strategy_v2 import arena, grid, mouse


class CoreV3Tests(unittest.TestCase):
    def test_pipeline_runs_hungarian_once_for_all_mice(self):
        a, b = mouse('a', 6, 1, speed=8), mouse('b', 8, 1, speed=8)
        state = arena([a, b], size=(12, 3), coins=(Coord(0, 1), Coord(10, 1)))
        with patch('core.assignment.hungarian', wraps=hungarian) as solve:
            actions = Strategy(grid(12, 3)).action(state)
        solve.assert_called_once()
        self.assertEqual(len(solve.call_args.args[0]), 2)
        self.assertEqual([x.path[-1] for x in actions], [Coord(0, 1), Coord(10, 1)])

    def test_occupied_loot_not_assigned(self):
        a, b = mouse('a', 1, 1), mouse('b', 2, 1)
        state = arena([a, b], coins=(b.position, Coord(4, 1)))
        g, mem = grid(), Memory(Params())
        mem.update(state, g)
        ctx = TurnContext(state, mem, TurnFields(g, state, mem))
        goals = list(LootGoalProvider().candidates(ctx, a))
        self.assertEqual({goal.pos for goal in goals}, {Coord(4, 1)})

    def test_bag_that_cannot_be_collected_temporarily_ignored(self):
        g = grid()
        st = Strategy(g, Params(goal_retry=10))
        a = mouse('a', 1, 1)
        bag = Bag(Coord(3, 1))
        first = arena([a], bags=(bag,))
        action = st.action(first)[0]
        self.assertEqual(action.path[-1], bag.position)
        a = replace(a, position=bag.position)
        action = st.action(arena([a], turn=2, bags=(bag,)))[0]
        self.assertTrue(st.mem.agent('a').blocked(('loot', bag.position), 2))
        self.assertTrue(action.path)
        a = replace(a, position=action.path[-1])
        action = st.action(arena([a], turn=3, bags=(bag,)))[0]
        self.assertNotEqual(st.mem.agent('a').goal.key, ('loot', bag.position))
        self.assertNotEqual(action.path[-1], bag.position)
        self.assertFalse(st.mem.agent('a').blocked(('loot', bag.position), 12))

    def test_a_b_a_cycle_blacklists_loot_and_reassigns(self):
        g = grid()
        st = Strategy(g, Params(goal_retry=10))
        a = mouse('a', 1, 1, speed=2)
        loot = Coord(7, 1)
        # Server sends us back to A after progressing toward loot (e.g. teleport).
        action = st.action(arena([a], coins=(loot,)))[0]
        self.assertEqual(st.mem.agent('a').goal.key, ('loot', loot))
        self.assertTrue(action.path)
        b = replace(a, position=action.path[-1])
        st.action(arena([b], turn=2, coins=(loot,)))
        st.action(arena([a], turn=3, coins=(loot,)))
        state = st.mem.agent('a')
        self.assertTrue(state.blocked(('loot', loot), 3))
        self.assertNotEqual(state.goal.key if state.goal else None, ('loot', loot))

    def test_two_stalls_blacklist_target(self):
        st = Strategy(grid(), Params(goal_retry=10))
        a = mouse('a', 1, 1, speed=2)
        loot = Coord(7, 1)
        for turn in (1, 2, 3):
            st.action(arena([a], turn=turn, coins=(loot,)))
        self.assertTrue(st.mem.agent('a').blocked(('loot', loot), 3))

    def test_progress_with_pickup_does_not_trigger_false_cycle(self):
        st = Strategy(grid())
        a = mouse('a', 1, 1, speed=2)
        loot = Coord(5, 1)
        first = st.action(arena([a], coins=(loot,)))[0]
        b = replace(a, position=first.path[-1])
        st.action(arena([b], turn=2, coins=(loot,)))
        # Inventory changed while returning to a recent coordinate.
        from domain.models.arena_view import Pocket
        a = replace(a, pocket=Pocket(coins=1))
        st.action(arena([a], turn=3, coins=(loot,)))
        self.assertFalse(st.mem.agent('a').blocked(('loot', loot), 3))

    def test_plan_avoids_active_ball_before_assignment(self):
        g = grid(15, 15)
        a = mouse('a', 2, 1, speed=8)
        # Horizontal ball blocks direct approach to loot; safe path goes around.
        ball = VisibleTrap(Coord(2, 2), facing=Direction.RIGHT)
        state = arena([a], size=(15, 15), coins=(Coord(2, 3),), traps=(ball,))
        st = Strategy(g)
        action = st.action(state)[0]
        self.assertEqual(action.path[-1], Coord(2, 3))
        self.assertFalse(set(action.path) & {Coord(x, 2) for x in range(2, 9)})

    def test_dead_mouse_memory_removed(self):
        g, mem = grid(), Memory(Params())
        a, b = mouse('a', 1, 1), mouse('b', 2, 1)
        mem.update(arena([a, b]), g)
        self.assertEqual(set(mem.agents), {'a', 'b'})
        mem.update(arena([b], turn=2), g)
        self.assertEqual(set(mem.agents), {'b'})

    def test_no_candidates_hungarian_uses_idle_columns(self):
        self.assertEqual(hungarian([]), [])
        self.assertEqual(hungarian([[10, 1], [1, 10]]), [1, 0])
        with self.assertRaises(ValueError):
            hungarian([[1], [2]])


if __name__ == '__main__':
    unittest.main()
