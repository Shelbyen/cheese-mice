from dataclasses import dataclass
from enum import StrEnum

from domain.models.common import Direction, Coord


class MoveActionType(StrEnum):
    MOVE = "move"
    DASH = "dash"
    TURN = "turn"
    HEAL = "heal"
    WAIT = "wait"
    RECALL = "recall"
    UNKNOWN = "unknown"


class StopReason(StrEnum):
    BORDER = "border"
    WALL = "wall"
    SPAWN = "spawn"
    COLLISION = "collision"
    TRAP = "trap"
    TELEPORT = "teleport"
    INVALID = "invalid"
    NO_CHEESE = "noCheese"
    DEAD = "dead"
    RECALLED = "recalled"
    NONE = ""


@dataclass(frozen=True)
class Equipment:
    armor: int = 0
    belt: int = 0
    boots: int = 0
    cap: int = 0


@dataclass(frozen=True)
class Pocket:
    cheese: int = 0
    coins: int = 0


@dataclass(frozen=True)
class Bag:
    position: Coord
    cheese: int = 0
    coins: int = 0
    boots: int = 0
    belt: int = 0
    armor: int = 0
    cap: int = 0


@dataclass(frozen=True)
class MouseState:
    id: str
    position: Coord
    facing: Direction
    hp: int
    speed: int
    dash_cooldown: int = 0
    immunity_turns: int = 0
    equipment: Equipment = Equipment()
    pocket: Pocket = Pocket()


@dataclass(frozen=True)
class EnemyMouse:
    id: str
    team_id: str
    position: Coord
    facing: Direction
    hp: int
    speed: int
    dash_cooldown: int = 0
    immunity_turns: int = 0
    equipment: Equipment = Equipment()
    pocket: Pocket = Pocket()
    seen_by: tuple[str, ...] = ()
    walked: tuple[Coord, ...] = ()


@dataclass(frozen=True)
class VisibleTrap:
    position: Coord
    type: str = "ball"
    active: bool = True
    facing: Direction = Direction.UNKNOWN


@dataclass(frozen=True)
class MoveReport:
    mouse_id: str
    action: MoveActionType
    requested: int
    steps: int
    completed: bool
    alive: bool
    position: Coord
    facing: Direction
    reason: StopReason = StopReason.NONE


@dataclass(frozen=True)
class ArenaView:
    round_id: str
    turn_no: int
    next_turn_in: float
    size: tuple[int, int] = (0, 0)
    cells: tuple[Coord, ...] = ()
    walls: tuple[Coord, ...] = ()
    evacuation_cells: tuple[Coord, ...] = ()
    cheese: tuple[Coord, ...] = ()
    coins: tuple[Coord, ...] = ()
    bags: tuple[Bag, ...] = ()
    mice: tuple[MouseState, ...] = ()
    enemies: tuple[EnemyMouse, ...] = ()
    traps: tuple[VisibleTrap, ...] = ()
    moves: tuple[MoveReport, ...] = ()