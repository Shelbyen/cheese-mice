import io
import json
import queue
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from presentation.main import Viewer
from presentation.preview import next_poll_delay, poll_live, validate_arena
from presentation.state import ArenaState


def arena(turn=100, remaining=0.5):
    return {'roundId': 'round', 'turnNo': turn, 'nextTurnIn': remaining,
            'size': [20, 20]}


class TimerTests(unittest.TestCase):
    def test_poll_follows_server_timer(self):
        self.assertAlmostEqual(next_poll_delay(0.5, 10.0, 10.0), 0.53)
        self.assertAlmostEqual(next_poll_delay(2.0, 10.0, 10.1), 1.93)
        self.assertAlmostEqual(next_poll_delay(0.5, 10.0, 10.1), 0.43)

    def test_minimum_delay(self):
        self.assertEqual(next_poll_delay(0.01, 10.0, 10.0), 0.35)
        self.assertEqual(next_poll_delay(0.0, 10.0, 12.0), 0.35)

    def test_invalid_timer(self):
        for value in (float('nan'), float('inf'), '1.5'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_arena(arena(remaining=value))

    def test_live_poll_uses_server_delay(self):
        view = Mock()
        stop = Mock()
        stop.is_set.side_effect = [False, True]
        payload = io.BytesIO(json.dumps(arena()).encode())
        with patch('presentation.preview.urlopen', return_value=payload), \
                patch('presentation.preview.time.monotonic',
                      side_effect=[10.0, 10.1]):
            poll_live(view, 'fake-token', 'test', stop)
        view.publish.assert_called_once_with(arena(), received_at=10.0)
        self.assertAlmostEqual(stop.wait.call_args.args[0], 0.43)

    def test_snapshot_time_survives_ui_queue(self):
        view = Viewer.__new__(Viewer)
        view.inbox = queue.SimpleQueue()
        view.state = ArenaState()
        view.fit = Mock()
        view.follow = False
        view.publish(arena(), received_at=10.0)
        kind, data = view.inbox.get_nowait()
        self.assertEqual(kind, 'arena')
        with patch('presentation.main.time.monotonic', return_value=10.2):
            view.update(*data)
        self.assertEqual(view.updated_at, 10.0)
        self.assertEqual(view.state.turn, 100)
        view.update(arena(101, 1.4), received_at=10.6)
        self.assertEqual(view.updated_at, 10.6)
        self.assertEqual(view.state.turn, 101)
        view.update(arena(100), received_at=10.8)
        self.assertEqual(view.updated_at, 10.6)
        self.assertEqual(view.state.turn, 101)


if __name__ == '__main__':
    unittest.main()
