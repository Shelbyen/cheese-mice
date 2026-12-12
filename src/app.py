import time

from config import AppConfig
from data.network.dats_client import HttpDatsClient
from domain import DatsClient, dats_client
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
        last_turn = None
        while True:
            state = self.client.get_arena()
            if state.turn_no == last_turn:
                time.sleep(0.4)  # держим <3 запросов/с
                continue
            last_turn = state.turn_no
            actions = self.solver.step(state)
            self.client.move(
                turn_number=state.turn_no,
                round_id=state.round_id,
                actions=actions,
            )
            self.viewer.update(state, actions)
            time.sleep(max(0.0, state.next_turn_in - 0.1))

def main(config: AppConfig):
    client = HttpDatsClient(
        base_url=config.base_url,
        token=config.token,
    )
    viewer = Viewer()
    solver = Solver()

    runner = Runner(
        client=client,
        viewer=viewer,
        solver=solver,
    )

    runner.run()

if __name__ == "__main__":
    config = AppConfig()
    main(config)
