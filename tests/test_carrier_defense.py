import unittest
from dataclasses import replace

from test_strategy_v2 import arena, grid, mouse
from core.strategy import Strategy
from domain.models.action import Heal, Move, Turn
from domain.models.arena_view import EnemyMouse, Equipment, Pocket
from domain.models.common import Coord, Direction


class DefenseTests(unittest.TestCase):
    def setUp(self):
        self.m = mouse('m', 10, 5, hp=40, coins=5)
        self.e = EnemyMouse('e', 'red', Coord(4, 5), Direction.RIGHT, 100, 8)

    def act(self, m=None, enemies=None, **kw):
        enemies = (self.e,) if enemies is None else enemies
        return Strategy(grid()).action(arena([m or self.m], enemies=enemies,
                                              evacuation_cells=(Coord(16, 5),), **kw))[0]

    def test_lethal_back_attack_turns_to_face_enemy(self):
        self.assertEqual(self.act(), Turn('m', Direction.LEFT))

    def test_two_cheese_before_simultaneous_attacks(self):
        other = replace(self.e, id='e2', position=Coord(10, 2), facing=Direction.DOWN)
        m = replace(self.m, hp=20, pocket=Pocket(cheese=2, coins=5))
        self.assertEqual(self.act(m, (self.e, other)), Heal('m', 2))

    def test_immunity_armor_wall_or_cooldown(self):
        for m, e, walls in [
            (replace(self.m, immunity_turns=1), self.e, ()),
            (replace(self.m, equipment=Equipment(armor=1)), self.e, ()),
            (self.m, replace(self.e, dash_cooldown=1), ()),
            (self.m, self.e, (Coord(7, 5),)),
            (self.m, replace(self.e, facing=Direction.LEFT), ()),
        ]:
            with self.subTest(m=m, e=e, walls=walls):
                self.assertIsInstance(self.act(m, (e,), walls=walls), Move)

    def test_range_excludes_target_and_counts_equipment(self):
        enemy = replace(self.e, position=Coord(0, 5))
        for x, boots, cheese, expected in [(12, 0, 0, Turn), (13, 0, 0, Move),
                                          (14, 1, 0, Turn), (15, 0, 1, Turn)]:
            m = replace(self.m, position=Coord(x, 5))
            e = replace(enemy, equipment=Equipment(boots=boots), pocket=Pocket(cheese))
            self.assertIsInstance(self.act(m, (e,)), expected)

    def test_next_turn_keeps_loot_and_faces_attack(self):
        m = mouse('m', 8, 6, hp=25, coins=1, speed=5)
        coin = Coord(10, 5)
        e = replace(self.e, dash_cooldown=1)
        act, = Strategy(grid()).action(arena([m], enemies=(e,), coins=(coin,)))
        self.assertEqual(act.path[-2:], (Coord(11, 5), coin))
        self.assertLessEqual(len(act.path), m.speed)
        for a, b in zip((m.position,) + act.path, act.path):
            self.assertEqual(abs(a.x - b.x) + abs(a.y - b.y), 1)
