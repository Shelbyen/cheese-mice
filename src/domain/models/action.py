from abc import ABC
from dataclasses import dataclass

from domain.models.common import Direction, Coord


class Action(ABC): ...

@dataclass(frozen=True)
class Recall(Action): ...


@dataclass(frozen=True)
class MiceAction(Action, ABC):
    mice_id: str


@dataclass(frozen=True)
class Heal(MiceAction):
    count: int


@dataclass(frozen=True)
class Turn(MiceAction):
    facing: Direction


@dataclass(frozen=True)
class Dash(MiceAction):
    boost: bool
    target_id: str
    path: tuple[Coord, ...]


@dataclass(frozen=True)
class Move(MiceAction):
    path: tuple[Coord, ...]
