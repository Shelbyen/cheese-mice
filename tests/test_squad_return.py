import unittest

from test_strategy_v2 import arena, grid, mouse, Coord, Strategy
from core.memory import EXPLORE, RETURN


class SquadReturnTests(unittest.TestCase):
    def setup_trip(self, mice):
        st = Strategy(grid())
        team = mice + [mouse(str(n), n, 12) for n in range(7 - len(mice))]
        st.action(arena(team, evacuation_cells=(Coord(21, 5),)))
        return st

    def test_empty_last_mouse_returns(self):
        m = mouse('a', 2, 5)
        st = self.setup_trip([m])
        action, = st.action(arena([m], turn=2))
        self.assertEqual(st.mem.agent('a').mode, RETURN)
        self.assertEqual(action.path[-1], Coord(7, 5))

    def test_quicker_mouse_collects_while_waiting(self):
        near, far = mouse('a', 19, 5, coins=1), mouse('b', 1, 5)
        st = self.setup_trip([near, far])
        coin = Coord(18, 6)
        actions = st.action(arena([near, far], turn=2, coins=(coin,)))
        self.assertEqual(actions[0].path[-1], coin)
        self.assertEqual(st.mem.agent('b').mode, RETURN)

    def test_new_ids_do_not_inherit_the_previous_trip(self):
        st = self.setup_trip([mouse('a', 2, 5)])
        st.action(arena([mouse('new', 2, 5)], turn=50))
        self.assertEqual(st.mem.agent('new').mode, EXPLORE)

    def test_unreachable_partner_keeps_collection_open(self):
        near, far = mouse('a', 4, 5), mouse('b', 24, 5)
        st = self.setup_trip([near, far])
        wall = tuple(Coord(23, y) for y in range(30))
        st.action(arena([near, far], turn=2, walls=wall))
        self.assertEqual(st.mem.agent('a').mode, EXPLORE)

    def test_rich_pickup_two_moves_away_keeps_exploring(self):
        m = mouse('a', 2, 5)
        st = self.setup_trip([m])
        pile = Coord(10, 5)
        action, = st.action(arena([m], turn=2, coins=(pile,) * 3))
        self.assertEqual(st.mem.agent('a').mode, EXPLORE)
        self.assertEqual(action.path[-1], Coord(7, 5))

    def test_short_time_before_deadline_uses_existing_endgame(self):
        m = mouse('a', 2, 5)
        st = self.setup_trip([m])
        st.mem.set_end_turn(17)
        st.action(arena([m], turn=2))
        self.assertEqual(st.mem.agent('a').mode, EXPLORE)
