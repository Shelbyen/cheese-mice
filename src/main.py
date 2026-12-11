from domain import DatsClient
from core import Solver
from presentation import Viewer

class Runner:
    def __init__(self, client: DatsClient, viewer: Viewer, solver: Solver):
        self.client: DatsClient = client
        self.solver: Solver = solver
        self.viewer: Viewer = viewer

    def _step(self):
        ...

    def run(self):
        while True:
            self._step()
