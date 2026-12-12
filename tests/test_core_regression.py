import sys
import unittest
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from core.main import Solver
from core.memory import Memory, RETURN
from core.params import Params
from core.strategy import Strategy
from core.turn_fields import ALTERNATIVE_RANGE
from domain.models.action import Dash, Heal, Move
from domain.models.arena_view import (EnemyMouse, Equipment, MoveActionType,
                                      MoveReport, Pocket, StopReason)
from domain.models.common import Coord, Direction
from test_strategy_v2 import arena, grid, mouse


class CoreRegressionTests(unittest.TestCase):
    def test_three_pickup_chain_beats_isolated_coin(self):
        m = mouse('a', 8, 4, speed=4)
        isolated, first = Coord(7, 4), Coord(12, 4)
        coins = (isolated, first, Coord(16, 4), Coord(20, 4))
        move, = Strategy(grid()).action(arena([m], coins=coins))
        self.assertEqual(move.path[-1], first)

    def test_chain_cannot_cross_wall(self):
        m = mouse('a', 8, 4, speed=4)
        isolated, first = Coord(7, 4), Coord(12, 4)
        walls = tuple(Coord(13, y) for y in range(10))
        coins = (isolated, first, Coord(14, 4))
        move, = Strategy(grid()).action(arena([m], coins=coins, walls=walls))
        self.assertEqual(move.path[-1], isolated)

    def test_only_one_slot_left_ignores_followup(self):
        m = mouse('a', 8, 4, speed=4, coins=4)
        isolated = Coord(7, 4)
        coins = (isolated, Coord(12, 4), Coord(16, 4))
        move, = Strategy(grid()).action(arena([m], coins=coins))
        self.assertEqual(move.path[-1], isolated)

    def test_intermediate_coin_before_distant_stack(self):
        m = mouse('a', 2, 4, speed=5)
        first = Coord(6, 4)
        coins = (first,) + (Coord(11, 4),) * 4
        move, = Strategy(grid()).action(arena([m], coins=coins))
        self.assertEqual(move.path[-1], first)

    def test_parallel_exit_lanes(self):
        team = [mouse('a', 2, 4, coins=5), mouse('b', 3, 4, coins=4)]
        exits = (Coord(5, 4), Coord(5, 5))
        moves = Strategy(grid()).action(arena(team, evacuation_cells=exits))
        self.assertEqual({a.path[-1] for a in moves}, set(exits))

    def test_richest_first_on_final_turn(self):
        team = [mouse('a', 4, 4, coins=1), mouse('b', 1, 4, coins=5)]
        exit_cell = Coord(5, 4)
        moves = Strategy(grid()).action(arena(team, turn=900, evacuation_cells=(exit_cell,)))
        self.assertEqual(moves[1].path[-1], exit_cell)
        self.assertFalse(moves[0].path)

    def test_safe_exit_before_heal(self):
        m = replace(mouse('a', 2, 4, hp=40), pocket=Pocket(cheese=1, coins=5))
        goal = Coord(5, 4)
        move, = Strategy(grid()).action(arena([m], turn=900, evacuation_cells=(goal,)))
        self.assertEqual(move.path[-1], goal)

    def test_pickup_without_delaying_evacuation(self):
        m = mouse('a', 2, 4, coins=2)
        coin, goal = Coord(6, 4), Coord(11, 4)
        move, = Strategy(grid()).action(arena([m], turn=898, coins=(coin,),
                                              evacuation_cells=(goal,)))
        self.assertEqual(move.path[-1], coin)

    def test_final_stack_respects_capacity_and_deadline(self):
        stack, goal = Coord(4, 6), Coord(5, 4)
        for turn, coins, expected in [(100, 1, stack), (899, 1, goal), (100, 4, goal)]:
            m = mouse('a', 2, 4, coins=coins)
            move, = Strategy(grid()).action(arena([m], turn=turn, coins=(stack,) * 4,
                                                  evacuation_cells=(goal,)))
            self.assertEqual(move.path[-1], expected)

    def test_exit_is_remembered_when_out_of_view(self):
        g = grid()
        st = Strategy(g)
        m = mouse('a', 2, 2, coins=5)
        exit_pos = Coord(25, 2)
        st.action(arena([m], evacuation_cells=(exit_pos,)))
        m = replace(m, position=Coord(7, 2))
        a = st.action(arena([m], turn=2))[0]
        self.assertIn(exit_pos, st.mem.exit_cells)
        self.assertEqual(a.path[-1], Coord(12, 2))

    def test_late_join_uses_absolute_round_deadline(self):
        st = Strategy(grid())
        m = mouse('a', 2, 2, coins=1)
        a = st.action(arena([m], turn=897,
                            evacuation_cells=(Coord(20, 2),)))[0]
        self.assertEqual(st.mem.end_turn, 900)
        self.assertEqual(st.mem.agent('a').mode, RETURN)
        self.assertEqual(a.path[-1], Coord(7, 2))

    def test_full_mouse_seeks_center_when_exit_unknown(self):
        g = grid(30, 30)
        st = Strategy(g)
        m = mouse('a', 10, 10, coins=5)
        a = st.action(arena([m], size=(100, 100),
                            cheese=(Coord(9, 10),)))[0]
        self.assertEqual(st.mem.agent('a').mode, RETURN)
        self.assertTrue(a.path)
        self.assertNotEqual(a.path[-1], Coord(9, 10))

    def test_nearby_exit_with_one_coin(self):
        st = Strategy(grid())
        m = mouse('a', 2, 2, coins=1)
        a = st.action(arena([m], evacuation_cells=(Coord(4, 2),)))[0]
        self.assertEqual(a.path[-1], Coord(4, 2))

    def test_two_returning_mice_have_distinct_endpoints(self):
        a = mouse('a', 3, 5, coins=5, speed=8)
        b = mouse('b', 3, 6, coins=5, speed=8)
        actions = Strategy(grid()).action(arena(
            [a, b], evacuation_cells=(Coord(8, 5),)))
        ends = {action.path[-1] if action.path else m.position
                for m, action in zip([a, b], actions)}
        self.assertEqual(len(ends), 2)
        self.assertIn(Coord(8, 5), ends)

    def test_does_not_end_on_stationary_ally(self):
        a = mouse('a', 3, 5)
        b = replace(mouse('b', 4, 5, hp=40), pocket=Pocket(cheese=1))
        actions = Strategy(grid()).action(arena([a, b], coins=(b.position,)))
        self.assertIsInstance(actions[1], Heal)
        self.assertNotEqual(actions[0].path[-1] if actions[0].path
                            else a.position, b.position)

    def test_dash_uses_initial_heading_even_if_back_attack_available(self):
        m = mouse('a', 2, 5, face=Direction.UP)
        enemy = EnemyMouse('e', 't', Coord(9, 5), Direction.RIGHT, 20, 8,
                           seen_by=('a',))
        action = Strategy(grid()).action(arena([m], enemies=(enemy,)))[0]
        self.assertIsInstance(action, Dash)
        self.assertEqual(action.path[-2], Coord(9, 6))

    def test_same_heading_cannot_double_book_attack_position(self):
        a, b = mouse('a', 2, 5), mouse('b', 2, 6)
        enemy = EnemyMouse('e', 't', Coord(9, 5), Direction.RIGHT, 80, 8,
                           seen_by=('a', 'b'), pocket=Pocket(coins=5))
        actions = Strategy(grid()).action(arena([a, b], enemies=(enemy,)))
        self.assertFalse(any(isinstance(action, Dash) for action in actions))

    def test_returning_mouse_not_used_for_group_attack(self):
        a = mouse('a', 2, 5, coins=3)
        enemy = EnemyMouse('e', 't', Coord(9, 5), Direction.RIGHT, 20, 8,
                           seen_by=('a',))
        st = Strategy(grid(), Params(return_coins=3))
        a1 = st.action(arena([a], evacuation_cells=(Coord(20, 5),),
                             enemies=(enemy,)))[0]
        self.assertIsInstance(a1, Move)

    def test_trap_cooldown_does_not_create_permanent_wall(self):
        mem, g = Memory(Params()), grid()
        pos = Coord(7, 5)
        m = mouse('a', 5, 5)
        mem.update(arena([m], turn=10), g)
        mem.remember(arena([m], turn=10), {'a': Move('a', (Coord(6, 5), pos))}, {})
        rep = MoveReport('a', MoveActionType.MOVE, 2, 2, False, True,
                         pos, Direction.RIGHT, StopReason.TRAP)
        mem.update(arena([m], turn=11, moves=(rep,)), g)
        self.assertNotIn(pos, g.walls)
        self.assertNotIn(pos, mem.active_traps(15))
        self.assertIn(pos, mem.active_traps(16))

    def test_probe_from_single_known_cell(self):
        m = mouse('a', 1, 1)
        solver = Solver(Params())
        a = solver.step(arena([m], cells=(m.position,), size=(20, 20)))[0]
        self.assertEqual(len(a.path), 1)
        self.assertEqual(abs(a.path[0].x-1) + abs(a.path[0].y-1), 1)

    def test_round_change_resets_memory(self):
        solver = Solver(Params())
        m = mouse('a', 1, 1)
        first = arena([m], cells=(m.position,), coins=(Coord(2, 1),))
        solver.step(first)
        self.assertIn(Coord(2, 1), solver.strategy.mem.items['coins'])
        solver.step(replace(first, round_id='r2', coins=()))
        self.assertFalse(solver.strategy.mem.items['coins'])

    def test_many_mice_do_not_idle_at_one_frontier_cluster(self):
        g = grid(10, 10)
        mice = [mouse(str(i), 2, i+1, speed=5) for i in range(7)]
        st = Strategy(g, Params(frontier_cell=100))
        actions = st.action(arena(mice, size=(100, 100)))
        ends = {action.path[-1] if action.path else m.position
                for m, action in zip(mice, actions)}
        self.assertEqual(len(ends), 7)
        self.assertGreaterEqual(sum(bool(a.path) for a in actions), 5)

    def test_no_unbounded_bfs_per_mouse(self):
        g = grid(100, 100)
        mice = [mouse(str(i), 2, i+1, speed=8) for i in range(7)]
        with patch.object(g, 'bfs', wraps=g.bfs) as bfs:
            Strategy(g).action(arena(mice, size=(120, 120)))
        self.assertLessEqual(bfs.call_count, len(mice))
        for call in bfs.call_args_list:
            self.assertEqual(call.kwargs.get('max_depth'), ALTERNATIVE_RANGE)

    def test_explicit_end_turn_survives_first_step(self):
        solver = Solver(Params())
        solver.set_end_turn(555)
        solver.step(arena([mouse('a', 1, 1)]))
        self.assertEqual(solver.strategy.mem.end_turn, 555)


if __name__ == '__main__':
    unittest.main()
