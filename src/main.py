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

    import time

    def run(self):
        last_turn = None
        while True:
            state = self.client.get_arena()
            if state.turn_no == last_turn:
                time.sleep(0.4)  # держим <3 запросов/с
                continue
            last_turn = state.turn_no
            actions = self.solver.step(state)
            self.client.move(state.round_id, state.turn_no, actions)
            self.viewer.update(state, actions)
            time.sleep(max(0.0, state.next_turn_in - 0.1))
