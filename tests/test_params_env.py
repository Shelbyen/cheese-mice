import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from core.main import Solver
from core.params import Params


class ParamsEnvTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'params.json'
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_environment_only(self):
        os.environ['PARAMS_JSON'] = '{"coin_value": 19, "attack_enabled": false}'
        params = Params.load(self.path)
        self.assertEqual(params.coin_value, 19)
        self.assertIs(params.attack_enabled, False)
        self.assertEqual(params.round_turns, 900)

    def test_merge_and_priority(self):
        self.path.write_text('{"coin_value": 7, "return_margin": 12}')
        os.environ['PARAMS_JSON'] = '{"coin_value": 20, "unknown": 1}'
        params = Params.load(self.path)
        self.assertEqual(params.coin_value, 20)
        self.assertEqual(params.return_margin, 12)
        self.assertFalse(hasattr(params, 'unknown'))

    def test_path_from_environment(self):
        self.path.write_text('{"return_margin": 15}')
        os.environ['PARAMS_PATH'] = str(self.path)
        self.assertEqual(Params.load().return_margin, 15)

    def test_explicit_path_has_priority(self):
        os.environ['PARAMS_PATH'] = str(self.path)
        other = self.path.with_name('other.json')
        other.write_text('{"round_turns": 600}')
        self.assertEqual(Params.load(other).round_turns, 600)

    def test_missing_env_path_is_error(self):
        os.environ['PARAMS_PATH'] = str(self.path)
        with self.assertRaisesRegex(FileNotFoundError, 'PARAMS_PATH'):
            Params.load()

    def test_invalid_json_and_type(self):
        for raw in ('{bad', '[]', '{"attack_enabled": "false"}',
                    '{"round_turns": true}', '{"coin_value": NaN}'):
            with self.subTest(raw=raw):
                os.environ['PARAMS_JSON'] = raw
                with self.assertRaises(ValueError):
                    Params.load(self.path)

    def test_solver_reads_environment(self):
        os.environ['PARAMS_JSON'] = json.dumps({'return_coins': 3})
        self.assertEqual(Solver().params.return_coins, 3)
        self.assertEqual(Solver(Params(return_coins=1)).params.return_coins, 1)


if __name__ == '__main__':
    unittest.main()
