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
