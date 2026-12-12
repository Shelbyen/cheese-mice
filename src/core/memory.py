"""Round memory. All per-mouse state is stored in one record."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from core.interfaces import GoalCandidate
from core.params import Params
from domain.models.action import Dash, Move
from domain.models.arena_view import ArenaView, MouseState, StopReason
from domain.models.common import Coord

RETURN = 'RETURN'
EXPLORE = 'EXPLORE'


@dataclass
class MouseMemory:
    mode: str = EXPLORE
    goal: GoalCandidate | None = None
    path: tuple[Coord, ...] = ()
    position: Coord | None = None
    inventory: tuple | None = None
    history: deque = field(default_factory=lambda: deque(maxlen=6))
    failed_until: dict[tuple, int] = field(default_factory=dict)
    stalled: int = 0
    squad_peak: int = 0

    def blocked(self, key, turn):
        return self.failed_until.get(key, 0) > turn

    def revisit_cost(self, position):
        # Prefer fresh endpoints without making an essential corridor impassable.
        return sum(pos == position for pos, _ in self.history)


def inventory(mouse: MouseState):
    return mouse.pocket, mouse.equipment


class Memory:
    def __init__(self, params: Params):
        self.params = params
        self.end_turn = params.round_turns
        self.items = {kind: set() for kind in ('coins', 'cheese', 'bag')}
        self.exit_cells: set[Coord] = set()
        self.frontier_retry: dict[Coord, int] = {}
        self.pending_walls: set[Coord] = set()
        self.trap_turn: dict[Coord, int] = {}
        self.last_turn: int | None = None
        self.agents: dict[str, MouseMemory] = {}

    def agent(self, mouse_id):
        if mouse_id not in self.agents:
            self.agents[mouse_id] = MouseMemory()
        return self.agents[mouse_id]

    @property
    def dead_frontier(self):
        return set(self.frontier_retry)

    def set_end_turn(self, turn):
        self.end_turn = turn

    def turns_left(self, arena):
        return max(0, self.end_turn - arena.turn_no)

    def update(self, arena: ArenaView, game_map):
        live = {m.id for m in arena.mice}
        # Reports may include dead mice, so read them before removing memory.
        consecutive = self.last_turn is not None and arena.turn_no == self.last_turn + 1
        if consecutive or self.last_turn is None:
            self._learn_reports(arena)
        self._items(arena)
        new = set(arena.evacuation_cells) - self.exit_cells
        self.exit_cells.update(new)
        game_map.update(new, ())
        frontier = game_map.frontier()
        turn = arena.turn_no
        self.frontier_retry = {p: end for p, end in self.frontier_retry.items()
                               if end > turn and p in frontier}
        for m in arena.mice:
            state = self.agent(m.id)
            state.squad_peak = max(state.squad_peak, len(live))
            if consecutive:
                self._observe(m, state, frontier, turn)
            elif self.last_turn is not None and turn != self.last_turn:
                # A skipped turn invalidates the previous path/position comparison.
                state.history.clear()
                state.stalled = 0
                state.goal = None
                state.path = ()
                if not m.pocket.coins:
                    state.mode = EXPLORE
            if not state.history or state.history[-1][0] != m.position:
                state.history.append((m.position, None))
            state.failed_until = {key: end for key, end in state.failed_until.items()
                                  if end > turn}
        self.agents = {mid: state for mid, state in self.agents.items() if mid in live}
        standing = {m.position for m in arena.mice}
        ready = self.pending_walls - standing
        if ready:
            game_map.update((), ready)
            self.pending_walls.difference_update(ready)

    def _observe(self, mouse, state, frontier, turn):
        goal = state.goal
        changed = state.inventory is not None and inventory(mouse) != state.inventory
        if changed:
            state.history.clear()
            state.stalled = 0
            # A changed loadout can make a previously useless bag collectible.
            state.failed_until = {k: v for k, v in state.failed_until.items()
                                  if k[0] != 'loot'}
        moved = state.position != mouse.position
        state.stalled = state.stalled + 1 if goal and not moved and not changed else 0
        previous = list(state.history)
        # Match an actual repeated movement (A-B-A or longer), not a heal/wait.
        repeated = moved and not changed and any(p == mouse.position for p, _ in previous[-5:])
        no_pickup = (goal and goal.key[0] == 'loot' and mouse.position == goal.pos
                     and not changed and state.inventory is not None)
        arrived_frontier = (goal and goal.key[0] in ('frontier', 'probe')
                            and mouse.position == goal.pos and goal.pos in frontier)
        if arrived_frontier:
            self.frontier_retry[goal.pos] = turn + self.params.frontier_retry
        if goal and (repeated or state.stalled >= 2 or no_pickup):
            keys = {goal.key}
            if repeated:
                keys.update(k for _, k in previous[-3:] if k is not None)
            for key in keys:
                state.failed_until[key] = turn + self.params.goal_retry
            state.goal = None
            state.stalled = 0
        if moved:
            state.history.append((mouse.position, goal.key if goal else None))

    def remember(self, arena, actions, goals):
        self.last_turn = arena.turn_no
        for m in arena.mice:
            state = self.agent(m.id)
            action = actions.get(m.id)
            state.path = (action.path[:-1] if isinstance(action, Dash)
                          else action.path if isinstance(action, Move) else ())
            state.goal = goals.get(m.id)
            state.position = m.position
            state.inventory = inventory(m)

    def _items(self, arena):
        visible = set(arena.cells) | {m.position for m in arena.mice}
        now = {'coins': set(arena.coins), 'cheese': set(arena.cheese),
               'bag': {b.position for b in arena.bags}}
        for kind, current in now.items():
            self.items[kind].difference_update(visible - current)
            self.items[kind].update(current)

    def _learn_reports(self, arena):
        for r in arena.moves:
            state = self.agents.get(r.mouse_id)
            if r.reason in (StopReason.SPAWN, StopReason.WALL, StopReason.BORDER):
                if state and 0 <= r.steps < len(state.path):
                    self.pending_walls.add(state.path[r.steps])
            elif r.reason == StopReason.TRAP:
                self._learn_trap(r.position, arena.turn_no - 1)
            elif r.reason == StopReason.TELEPORT and state:
                if 0 < r.steps <= len(state.path):
                    self._learn_trap(state.path[r.steps - 1], arena.turn_no - 1)
                elif r.steps == 0 and state.position is not None:
                    self._learn_trap(state.position, arena.turn_no - 1)

    def _learn_trap(self, pos, turn):
        self.trap_turn[pos] = turn
        if self.params.trap_as_wall:
            self.pending_walls.add(pos)

    def active_traps(self, turn):
        return {p for p, last in self.trap_turn.items() if turn >= last + 6}
