from domain import DatsClient
from core import Solver
from presentation import Viewer

class Runner:
    def __init__(self, client: DatsClient, viewer: Viewer, solver: Solver):
        self.client: DatsClient = client
        self.solver: Solver = solver
        self.viewer: Viewer = viewer

    def _step(self):
        state = self.client.get_arena()
        action = self.solver.step(state)
        self.viewer.update(action)

    def run(self):
        while True:
            self._step()
