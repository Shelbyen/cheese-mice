"""Три вида «деталей» конвейера. Новая стратегия = реализовать один из них."""
from __future__ import annotations

from typing import Iterable, NamedTuple, Protocol

from domain.models.action import MiceAction, Move
from domain.models.arena_view import MouseState
from domain.models.common import Coord


class Cand(NamedTuple):
    """Кандидатная цель для конкретной мыши."""
    key: object              # идентичность цели: одна цель = один ключ на всех мышей
    pos: Coord               # куда идти
    turns: float             # сколько ходов пути
    value: float             # ценность в «ходах» (больше = лучше)
    path: tuple | None = None  # готовый путь (если из глобального поля)


class Override(Protocol):
    """Полностью решает действие мыши или возвращает None."""
    def decide(self, ctx, mouse: MouseState) -> MiceAction | None: ...


class GoalProvider(Protocol):
    """Поставляет кандидатные цели; распределяет их Assigner."""
    def candidates(self, ctx, mouse: MouseState) -> Iterable[Cand]: ...


class PathFilter(Protocol):
    """Правит уже выбранный путь (шары, коллизии...)."""
    def prepare(self, ctx) -> None: ...
    def apply(self, ctx, mouse: MouseState, move: Move) -> Move: ...
