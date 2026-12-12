import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from domain.models.action import Dash, Heal, Move, Recall, Turn
from domain.models.arena_view import ArenaView, EnemyMouse, MouseState
from domain.models.common import Coord, Direction
from domain.models.errors import TransportError
from presentation.adapter import action_to_dict, arena_to_dict
from runner import Runner


MOUSE = MouseState('m1', Coord(1, 2), Direction.RIGHT, 100, 8)
ACTION = Move(mice_id='m1', path=(Coord(2, 2),))


def arena(round_id='r1', turn=1, remaining=1.5, mice=(MOUSE,)):
    return ArenaView(round_id, turn, remaining, size=(20, 20), mice=mice)


class FakeClock:
    def __init__(self):
        self.now = 10.0

    def __call__(self):
        return self.now

    def wait(self, delay):
        self.now += delay
        return False


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.viewer = Mock()
        self.solver = Mock()
        self.client.get_arena.return_value = arena()
        self.solver.step.return_value = [ACTION]
        self.runner = Runner(self.client, self.viewer, self.solver)
        self.clock = FakeClock()
        self.runner.clock = self.clock
        self.runner.stop = Mock()
        self.runner.stop.wait.side_effect = self.clock.wait

    def test_restored_map_is_forwarded_to_viewer(self):
        self.solver.map.free = {Coord(7, 8)}
        self.solver.map.walls = {Coord(8, 8)}
        self.solver.strategy.mem.exit_cells = {Coord(9, 8)}

        with patch('runner.checkpoint.restore', return_value=('r1', 0)), \
             patch('runner.checkpoint.save'):
            self.runner._step()

        self.assertEqual(
            self.viewer.publish.call_args.kwargs['memory'],
            ({(7, 8)}, {(8, 8)}, {(9, 8)}),
        )

    def test_adapter(self):
        enemy = EnemyMouse('e1', 'team', Coord(3, 2), Direction.LEFT,
                           90, 8, seen_by=('m1',))
        state = ArenaView('r1', 1, 1.5, size=(20, 20),
                          mice=(MOUSE,), enemies=(enemy,),
                          evacuation_cells=(Coord(10, 10),))
        result = arena_to_dict(state)
        self.assertEqual(result['roundId'], 'r1')
        self.assertEqual(result['nextTurnIn'], 1.5)
        self.assertEqual(result['mice'][0]['position'], [1, 2])
        self.assertEqual(result['enemy'][0]['seenBy'], ['m1'])
        self.assertEqual(result['evacuationCells'], [[10, 10]])
        self.assertEqual(action_to_dict(ACTION),
                         {'id': 'm1', 'path': [[2, 2]]})
        self.assertEqual(action_to_dict(Heal('m1', 1))['heal'], 1)
        self.assertEqual(action_to_dict(Turn('m1', Direction.UP))['facing'],
                         'up')
        self.assertEqual(action_to_dict(Dash('m1', True, 'e1',
                                              (Coord(3, 2),)))['target'], 'e1')

    def test_send_once_and_new_round(self):
        self.runner._step()
        self.client.move.assert_called_once_with(turn_number=1,
                                                round_id='r1',
                                                actions=[ACTION])
        self.runner._step()
        self.assertEqual(self.solver.step.call_count, 1)
        self.assertEqual(self.client.move.call_count, 1)
        self.client.get_arena.return_value = arena('r2')
        self.runner._step()
        self.assertEqual(self.client.move.call_count, 2)

    def test_timer_counts_processing(self):
        def solve(state):
            self.clock.now += 0.6
            return [ACTION]
        self.solver.step.side_effect = solve
        delay = self.runner._step()
        self.assertAlmostEqual(delay, 0.93)
        self.assertEqual(self.viewer.publish.call_args.kwargs['received_at'],
                         10.0)

    def test_rate_spacing_and_late_turn(self):
        self.runner._step()
        self.assertAlmostEqual(self.clock.now, 10.35)
        self.client.get_arena.return_value = arena(turn=2, remaining=0.1)
        self.runner._step()
        self.assertEqual(self.client.move.call_count, 1)

    def test_failed_post_not_repeated(self):
        self.client.move.side_effect = TransportError('timeout')
        with self.assertRaises(TransportError):
            self.runner._step()
        self.runner._step()
        self.assertEqual(self.client.move.call_count, 1)

    def test_empty_squad(self):
        self.client.get_arena.return_value = arena(mice=())
        self.runner._step()
        self.solver.step.assert_not_called()
        self.client.move.assert_not_called()

    def test_recall(self):
        self.solver.step.return_value = Recall()
        self.runner._step()
        self.client.recall.assert_called_once_with(turn_number=1,
                                                  round_id='r1')
        self.client.move.assert_not_called()

    def test_headless_step(self):
        self.runner.viewer = None
        self.runner._step()
        self.client.move.assert_called_once()


if __name__ == '__main__':
    unittest.main()
