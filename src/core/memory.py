"""Память между ходами одного раунда (создаётся вместе со Strategy)."""
from __future__ import annotations

from core.params import Params
from domain.models.action import Dash, Move
from domain.models.arena_view import ArenaView, StopReason
from domain.models.common import Coord

RETURN = "RETURN"
EXPLORE = "EXPLORE"


class Memory:
    def __init__(self, params: Params):
        self.params = params
        self.round_id = None
        self.end_turn: int | None = None          # номер хода конца раунда
        self.items = {"coins": set(), "cheese": set(), "bag": set()}
        self.exit_cells: set[Coord] = set()
        self.dead_frontier: set[Coord] = set()
        self.dead_until: dict[Coord, int] = {}
        self.blocked: set[Coord] = set()          # ловушки, спавн (как стены)
        self._pending_block: set[Coord] = set()
        self.trap_turn: dict[Coord, int] = {}
        self.last_turn: int | None = None
        self.modes: dict[str, str] = {}
        self.last_path: dict[str, tuple] = {}
        self.last_goal: dict[str, Coord | None] = {}
        self.last_key: dict[str, object] = {}
        self.last_pos: dict[str, Coord] = {}
        self.stuck: dict[str, int] = {}

    # ---- публичные ----
    def set_end_turn(self, turn: int) -> None:
        """Точный конец раунда (например, из /api/rounds)."""
        self.end_turn = turn

    def update(self, arena: ArenaView, game_map) -> None:
        if arena.round_id != self.round_id:
            self.round_id = arena.round_id
            if self.end_turn is None:
                self.end_turn = self.params.round_turns
        live = {m.id for m in arena.mice}
        for mid in set(self.modes) - live:
            self.modes.pop(mid, None)
        self._items(arena)
        self._exit(arena, game_map)
        if self.last_turn is None or arena.turn_no == self.last_turn + 1:
            self._learn_from_reports(arena)
            self._stuck_and_dead(arena, game_map)
        self.dead_frontier.intersection_update(game_map.frontier())
        expired = {pos for pos, end in self.dead_until.items()
                   if end <= arena.turn_no or pos not in self.dead_frontier}
        self.dead_frontier.difference_update(expired)
        for pos in expired:
            self.dead_until.pop(pos, None)
        self._apply_blocks(arena, game_map)

    def turns_left(self, arena: ArenaView) -> int:
        end = self.end_turn if self.end_turn is not None else arena.turn_no
        return max(0, end - arena.turn_no)

    def remember(self, arena, actions, goals, keys) -> None:
        self.last_turn = arena.turn_no
        for m in arena.mice:
            a = actions.get(m.id)
            path = ()
            if isinstance(a, Dash):
                path = a.path[:-1]
            elif isinstance(a, Move):
                path = a.path
            self.last_path[m.id] = tuple(path)
            self.last_goal[m.id] = goals.get(m.id)
            self.last_key[m.id] = keys.get(m.id)
            self.last_pos[m.id] = m.position

    # ---- внутренние ----
    def _items(self, arena):
        visible = set(arena.cells) | {m.position for m in arena.mice}
        now = {
            "coins": set(arena.coins),
            "cheese": set(arena.cheese),
            "bag": {b.position for b in arena.bags},
        }
        for kind, cur in now.items():
            store = self.items[kind]
            store.difference_update({p for p in store if p in visible and p not in cur})
            store.update(cur)

    def _exit(self, arena, game_map):
        new = set(arena.evacuation_cells) - self.exit_cells
        if new:
            self.exit_cells |= new
            game_map.update(new, ())              # выход проходим

    def _learn_from_reports(self, arena):
        for r in arena.moves:
            path = self.last_path.get(r.mouse_id, ())
            if r.reason in (StopReason.SPAWN, StopReason.WALL):
                if 0 <= r.steps < len(path):
                    self._pending_block.add(path[r.steps])
            elif r.reason == StopReason.TRAP:
                self._learn_trap(r.position, arena.turn_no - 1)
            elif r.reason == StopReason.TELEPORT:
                if 0 < r.steps <= len(path):
                    self._learn_trap(path[r.steps - 1], arena.turn_no - 1)
                elif r.steps == 0 and r.mouse_id in self.last_pos:
                    self._learn_trap(self.last_pos[r.mouse_id], arena.turn_no - 1)

    def _learn_trap(self, pos, turn):
        self.trap_turn[pos] = turn
        if self.params.trap_as_wall:
            self._pending_block.add(pos)

    def active_traps(self, turn):
        return {p for p, last in self.trap_turn.items() if turn >= last + 6}

    def _stuck_and_dead(self, arena, game_map):
        frontier = game_map.frontier()
        for m in arena.mice:
            goal = self.last_goal.get(m.id)
            if goal is None:
                self.stuck[m.id] = 0
                continue
            if m.position == goal and goal in frontier:
                self.dead_frontier.add(goal)
                self.dead_until[goal] = arena.turn_no + self.params.frontier_retry
            moved = m.position != self.last_pos.get(m.id)
            tried = bool(self.last_path.get(m.id))
            if tried and not moved:
                self.stuck[m.id] = self.stuck.get(m.id, 0) + 1
                if self.stuck[m.id] >= 2:
                    self.dead_frontier.add(goal)
                    self.dead_until[goal] = arena.turn_no + self.params.frontier_retry
                    self.stuck[m.id] = 0
            else:
                self.stuck[m.id] = 0

    def _apply_blocks(self, arena, game_map):
        standing = {m.position for m in arena.mice}
        ready = {c for c in self._pending_block if c not in standing}
        if ready:
            game_map.update((), ready)
            self.blocked |= ready
            self._pending_block -= ready
