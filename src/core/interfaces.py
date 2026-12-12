"""Contracts for the three layers of the decision pipeline."""
from __future__ import annotations

from typing import Iterable, NamedTuple, Protocol, TYPE_CHECKING

from domain.models.action import MiceAction, Move
from domain.models.arena_view import MouseState
from domain.models.common import Coord

if TYPE_CHECKING:
    from core.context import TurnContext


class GoalCandidate(NamedTuple):
    key: tuple
    pos: Coord
    turns: float
    value: float
    path: tuple[Coord, ...] | None = None


class Override(Protocol):
    def prepare(self, ctx: TurnContext) -> None: ...
    def decide(self, ctx: TurnContext, mouse: MouseState) -> MiceAction | None: ...


class GoalProvider(Protocol):
    def candidates(self, ctx: TurnContext, mouse: MouseState) -> Iterable[GoalCandidate]: ...


class PathFilter(Protocol):
    def prepare(self, ctx: TurnContext) -> None: ...
    def apply(self, ctx: TurnContext, mouse: MouseState, move: Move) -> Move: ...
