import importlib.util
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))


@unittest.skipUnless(importlib.util.find_spec('pygame'),
                     'pygame not installed')
class RenderTests(unittest.TestCase):
    def test_draw_and_camera(self):
        os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
        os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
        from presentation.main import Viewer
        from presentation.demo import demo_frame
        view = Viewer((1280, 800))
        try:
            for i in range(3):
                view.update(*demo_frame(i), exit_pos=(27, 27))
                view.draw()
            before = view.world_pos(view.map_rect.center)
            view.zoom_at(view.map_rect.center, 2)
            self.assertEqual(view.world_pos(view.map_rect.center), before)
            view.draw()
            view.update({'roundId': 'empty', 'turnNo': 1})
            view.draw()
            view.update(*demo_frame(0))
            view.draw()
        finally:
            view.close()

    def test_auto_team_camera(self):
        os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
        os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
        from presentation.main import Viewer
        view = Viewer((1280, 800))
        try:
            def frame(turn, positions):
                mice = [{'id': str(i), 'position': p} for i, p in enumerate(positions)]
                view.update({'roundId': 'one', 'turnNo': turn, 'mice': mice})

            corners = [(5, 8), (1500, 1800)]
            frame(1, corners)
            view.handle(view.pg.event.Event(view.pg.VIDEORESIZE, w=800, h=620))
            for pos in corners:
                self.assertTrue(view.map_rect.inflate(-90, -90).collidepoint(view.screen_pos(pos)))
            wide = view.zoom
            frame(2, [(100, 120)] * 7)
            self.assertGreater(view.zoom, wide)
            self.assertEqual(view.screen_pos((100, 120)), view.map_rect.center)
            frame(3, [])
            self.assertEqual(view.screen_pos((100, 120)), view.map_rect.center)
            view.zoom_at(view.map_rect.center, 0.5)
            frame(4, corners)
            self.assertEqual(view.screen_pos((100, 120)), view.map_rect.center)
            view.handle(view.pg.event.Event(view.pg.KEYDOWN, key=view.pg.K_a))
            self.assertAlmostEqual(view.zoom, wide)
        finally:
            view.close()
