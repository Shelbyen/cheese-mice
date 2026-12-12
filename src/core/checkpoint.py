import logging
import os
import pickle
from collections import deque
from pathlib import Path

from core.common_map import CommonMap
from core.interfaces import GoalCandidate
from core.memory import Memory, MouseMemory
from core.strategy import Strategy
from domain.models.arena_view import Equipment, Pocket
from domain.models.common import Coord

logger = logging.getLogger(__name__)
ALLOWED = {(cls.__module__, cls.__name__): cls for cls in
           (Coord, Equipment, Pocket, GoalCandidate, MouseMemory, deque)}


class StateReader(pickle.Unpickler):
    def find_class(self, module, name):
        return ALLOWED[module, name]


def save(solver, arena):
    filename = os.getenv("BOT_STATE_FILE")
    if not filename:
        return
    try:
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        memory = vars(solver.strategy.mem).copy()
        del memory["params"]
        game = solver.map
        with temp.open("wb") as stream:
            pickle.dump((1, arena.round_id, arena.turn_no, game.size), stream)
            pickle.dump((game.free, game.walls, memory), stream, protocol=5)
        temp.replace(path)
    except Exception:
        logger.exception("Could not save bot state")


def restore(solver, arena):
    filename = os.getenv("BOT_STATE_FILE")
    if not filename:
        return None
    try:
        with Path(filename).open("rb") as stream:
            version, rid, turn, size = StateReader(stream).load()
            if (version != 1 or rid != arena.round_id or turn > arena.turn_no
                    or tuple(arena.size) != size):
                return None
            free, walls, data = StateReader(stream).load()
        memory = Memory(solver.params)
        if data.keys() != vars(memory).keys() - {"params"}:
            raise ValueError("Incompatible memory schema")
        vars(memory).update(data)
        if solver._end_turn is not None:
            memory.set_end_turn(solver._end_turn)
        game = CommonMap()
        game.set_size(size)
        game.update(free, walls)
        strategy = Strategy(game, solver.params)
        strategy.mem = memory
        solver.map, solver.strategy, solver.round_id = game, strategy, rid
        solver._end_turn = None
        logger.info("Restored round %s turn %s, %d cells", rid, turn, len(free))
        return rid, turn
    except FileNotFoundError:
        return None
    except Exception:
        logger.exception("Ignoring unreadable bot state")
        return None
