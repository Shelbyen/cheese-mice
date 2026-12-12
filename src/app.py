import argparse
import logging

from config import AppConfig
from core import Solver
from data.network.dats_client import HttpDatsClient
from presentation import Viewer
from runner import Runner


def main(config: AppConfig, headless=False):
    client = HttpDatsClient(
        base_url=config.base_url,
        token=config.token,
    )
    viewer = None if headless else Viewer()
    solver = Solver()
    runner = Runner(client=client, viewer=viewer, solver=solver)
    runner.run()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--headless', action='store_true')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s')
    try:
        main(AppConfig(), headless=args.headless)
    except KeyboardInterrupt:
        pass
