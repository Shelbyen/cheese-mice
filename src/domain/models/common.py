from dataclasses import dataclass
from enum import auto, StrEnum


class Direction(StrEnum):
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"
    UNKNOWN = auto()


@dataclass(frozen=True)
class Coord:
    x: int
    y: int

