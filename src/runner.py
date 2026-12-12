import logging
import math
import threading
import time

from core import checkpoint
from domain.models.action import Recall
from domain.models.errors import (
    AuthError, DatsError, ProtocolDecodeError, RateLimitError,
)
from presentation.adapter import action_to_dict, arena_to_dict


MIN_REQUEST_INTERVAL = 0.35
TURN_MARGIN = 0.03
SEND_MARGIN = 0.08
ERROR_DELAY = 1.0
RATE_LIMIT_DELAY = 3.0

logger = logging.getLogger(__name__)


class Runner:
    def __init__(self, client, viewer, solver):
        self.client = client
        self.viewer = viewer
        self.solver = solver
        self.stop = threading.Event()
        self.last_turn = None
        self.last_request_at = None
        self.failure = None
        self.restored_memory = None
        self.clock = time.monotonic

    def _request_slot(self, deadline=None):
        now = self.clock()
        delay = 0.0
        if self.last_request_at is not None:
            delay = max(0.0, self.last_request_at + MIN_REQUEST_INTERVAL - now)
        if deadline is not None and now + delay + SEND_MARGIN >= deadline:
            return False
        if self.stop.wait(delay):
            return False
        now = self.clock()
        if deadline is not None and now + SEND_MARGIN >= deadline:
            return False
        self.last_request_at = now
        return True

    def _publish(self, state, received_at, actions=None):
        if self.viewer is None:
            return
        commands = None
        if actions is not None and not isinstance(actions, Recall):
            commands = [action_to_dict(action) for action in actions]
        memory, self.restored_memory = self.restored_memory, None
        self.viewer.publish(arena_to_dict(state), commands,
                            received_at=received_at, memory=memory)

    def _status(self, message):
        if self.viewer is not None:
            self.viewer.publish_status(message)
        logger.info(message)

    def _step(self):
        if not self._request_slot():
            return 0.0
        state = self.client.get_arena()
        received_at = self.clock()
        if not math.isfinite(state.next_turn_in):
            raise ProtocolDecodeError('Invalid next_turn_in')
        deadline = received_at + max(0.0, state.next_turn_in)
        current = (state.round_id, state.turn_no)
        if self.last_turn is None:
            self.last_turn = checkpoint.restore(self.solver, state)
            if self.last_turn is not None and self.viewer is not None:
                # The solver checkpoint already contains the explored map,
                # but the viewer owns a separate ArenaState. Hydrate it with
                # the checkpoint when publishing the first arena snapshot.
                self.restored_memory = (
                    {(p.x, p.y) for p in self.solver.map.free},
                    {(p.x, p.y) for p in self.solver.map.walls},
                    {(p.x, p.y) for p in self.solver.strategy.mem.exit_cells},
                )
        fresh = (self.last_turn is None
                 or current[0] != self.last_turn[0]
                 or current[1] > self.last_turn[1])
        if not fresh:
            self._publish(state, received_at)
        else:
            self.last_turn = current
            if not state.mice or self.clock() + SEND_MARGIN >= deadline:
                self._publish(state, received_at, [])
                self._status(f'Turn {state.turn_no}: waiting')
            else:
                actions = self.solver.step(state)
                if actions is None:
                    raise TypeError('Solver.step must return actions, not None')
                recall = isinstance(actions, Recall)
                self._publish(state, received_at, actions)
                if actions and self._request_slot(deadline):
                    if recall:
                        self.client.recall(turn_number=state.turn_no,
                                           round_id=state.round_id)
                    else:
                        self.client.move(turn_number=state.turn_no,
                                         round_id=state.round_id,
                                         actions=actions)
                    checkpoint.save(self.solver, state)
                    self._status(f'Turn {state.turn_no}: commands sent')
                elif actions:
                    self._status(f'Turn {state.turn_no}: deadline missed')
                else:
                    self._status(f'Turn {state.turn_no}: no commands')
        return max(0.0, deadline + TURN_MARGIN - self.clock())

    def _loop(self):
        while not self.stop.is_set():
            try:
                delay = self._step()
            except AuthError:
                raise
            except RateLimitError as exc:
                logger.warning('%s', exc)
                self._status('Rate limit: waiting')
                delay = RATE_LIMIT_DELAY
            except DatsError as exc:
                logger.warning('%s', exc)
                self._status(f'API error: {type(exc).__name__}')
                delay = ERROR_DELAY
            self.stop.wait(delay)

    def _worker(self):
        try:
            self._loop()
        except Exception as exc:
            self.failure = exc
            self.stop.set()

    def run(self):
        if self.viewer is None:
            try:
                self._loop()
            finally:
                self.stop.set()
            return
        worker = threading.Thread(target=self._worker, daemon=True)
        worker.start()
        try:
            while not self.stop.is_set() and self.viewer.tick():
                pass
        finally:
            self.stop.set()
            self.viewer.close()
            worker.join(timeout=6.0)
        if self.failure is not None:
            raise self.failure
