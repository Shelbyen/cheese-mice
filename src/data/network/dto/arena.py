from pydantic import BaseModel, ConfigDict, Field, field_validator

from domain.models.arena_view import (
    ArenaView,
    Bag,
    EnemyMouse,
    Equipment,
    MouseState,
    MoveActionType,
    MoveReport,
    Pocket,
    StopReason,
    VisibleTrap,
)
from domain.models.common import Coord, Direction


def _to_coord(value: object) -> Coord:
    if isinstance(value, Coord):
        return value
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return Coord(x=int(value[0]), y=int(value[1]))
    raise ValueError(f"Expected [x, y] coordinate, got {value!r}")


def _to_coord_tuple(value: object) -> tuple[Coord, ...]:
    if not value:
        return ()
    if isinstance(value, (list, tuple)):
        return tuple(_to_coord(item) for item in value)
    raise ValueError(f"Expected list of coordinates, got {value!r}")


def _to_direction(value: object) -> Direction:
    if isinstance(value, Direction):
        return value
    if isinstance(value, str):
        normalized = value.lower()
        for item in Direction:
            if item.value == normalized:
                return item
    return Direction.UNKNOWN


def _to_action_type(value: object) -> MoveActionType:
    if isinstance(value, MoveActionType):
        return value
    if isinstance(value, str):
        normalized = value.lower()
        for item in MoveActionType:
            if item.value == normalized:
                return item
    return MoveActionType.UNKNOWN


def _to_stop_reason(value: object) -> StopReason:
    if isinstance(value, StopReason):
        return value
    if isinstance(value, str):
        for item in StopReason:
            if item.value == value or item.value.lower() == value.lower():
                return item
    return StopReason.NONE


class EquipmentDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    armor: int = 0
    belt: int = 0
    boots: int = 0
    cap: int = 0

    def to_domain(self) -> Equipment:
        return Equipment(
            armor=self.armor,
            belt=self.belt,
            boots=self.boots,
            cap=self.cap,
        )


class PocketDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    cheese: int = 0
    coins: int = 0

    def to_domain(self) -> Pocket:
        return Pocket(
            cheese=self.cheese,
            coins=self.coins,
        )


class BagDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    position: list[int]
    cheese: int = 0
    coins: int = 0
    boots: int = 0
    belt: int = 0
    armor: int = 0
    cap: int = 0

    def to_domain(self) -> Bag:
        return Bag(
            position=_to_coord(self.position),
            cheese=self.cheese,
            coins=self.coins,
            boots=self.boots,
            belt=self.belt,
            armor=self.armor,
            cap=self.cap,
        )


class MouseDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: str
    position: list[int]
    facing: str = ""
    hp: int = 0
    speed: int = 0
    dash_cooldown: int = Field(default=0, alias="dashCooldown")
    immunity_turns: int = Field(default=0, alias="immunityTurns")
    equipment: EquipmentDto = Field(default_factory=EquipmentDto)
    pocket: PocketDto = Field(default_factory=PocketDto)

    def to_domain(self) -> MouseState:
        return MouseState(
            id=self.id,
            position=_to_coord(self.position),
            facing=_to_direction(self.facing),
            hp=self.hp,
            speed=self.speed,
            dash_cooldown=self.dash_cooldown,
            immunity_turns=self.immunity_turns,
            equipment=self.equipment.to_domain(),
            pocket=self.pocket.to_domain(),
        )


class EnemyMouseDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: str
    team_id: str = Field(default="", alias="teamId")
    position: list[int]
    facing: str = ""
    hp: int = 0
    speed: int = 0
    dash_cooldown: int = Field(default=0, alias="dashCooldown")
    immunity_turns: int = Field(default=0, alias="immunityTurns")
    equipment: EquipmentDto = Field(default_factory=EquipmentDto)
    pocket: PocketDto = Field(default_factory=PocketDto)
    seen_by: list[str] = Field(default_factory=list, alias="seenBy")
    walked: list[list[int]] = Field(default_factory=list)

    def to_domain(self) -> EnemyMouse:
        return EnemyMouse(
            id=self.id,
            team_id=self.team_id,
            position=_to_coord(self.position),
            facing=_to_direction(self.facing),
            hp=self.hp,
            speed=self.speed,
            dash_cooldown=self.dash_cooldown,
            immunity_turns=self.immunity_turns,
            equipment=self.equipment.to_domain(),
            pocket=self.pocket.to_domain(),
            seen_by=tuple(self.seen_by),
            walked=_to_coord_tuple(self.walked),
        )


class VisibleTrapDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    position: list[int]
    type: str = "ball"
    active: bool = True
    facing: str = ""

    def to_domain(self) -> VisibleTrap:
        return VisibleTrap(
            position=_to_coord(self.position),
            type=self.type,
            active=self.active,
            facing=_to_direction(self.facing),
        )


class MoveReportDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    mouse_id: str = Field(alias="mouseId")
    action: str = ""
    requested: int = 0
    steps: int = 0
    completed: bool = False
    alive: bool = True
    position: list[int]
    facing: str = ""
    reason: str = ""

    def to_domain(self) -> MoveReport:
        return MoveReport(
            mouse_id=self.mouse_id,
            action=_to_action_type(self.action),
            requested=self.requested,
            steps=self.steps,
            completed=self.completed,
            alive=self.alive,
            position=_to_coord(self.position),
            facing=_to_direction(self.facing),
            reason=_to_stop_reason(self.reason),
        )


class ArenaViewDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    round_id: str = Field(alias="roundId")
    turn_no: int = Field(alias="turnNo")
    next_turn_in: float = Field(alias="nextTurnIn")
    size: list[int] = Field(default_factory=lambda: [0, 0])
    cells: list[list[int]] = Field(default_factory=list)
    walls: list[list[int]] = Field(default_factory=list)
    evacuation_cells: list[list[int]] = Field(default_factory=list, alias="evacuationCells")
    cheese: list[list[int]] = Field(default_factory=list)
    coins: list[list[int]] = Field(default_factory=list)
    bags: list[BagDto] = Field(default_factory=list)
    mice: list[MouseDto] = Field(default_factory=list)
    enemy: list[EnemyMouseDto] = Field(default_factory=list)
    traps: list[VisibleTrapDto] = Field(default_factory=list)
    moves: list[MoveReportDto] = Field(default_factory=list)

    @field_validator("size")
    @classmethod
    def _validate_size(cls, v: list[int]) -> list[int]:
        if len(v) != 2:
            raise ValueError(f"Expected size of length 2, got {v!r}")
        return v

    def to_domain(self) -> ArenaView:
        return ArenaView(
            round_id=self.round_id,
            turn_no=self.turn_no,
            next_turn_in=self.next_turn_in,
            size=(int(self.size[0]), int(self.size[1])),
            cells=_to_coord_tuple(self.cells),
            walls=_to_coord_tuple(self.walls),
            evacuation_cells=_to_coord_tuple(self.evacuation_cells),
            cheese=_to_coord_tuple(self.cheese),
            coins=_to_coord_tuple(self.coins),
            bags=tuple(b.to_domain() for b in self.bags),
            mice=tuple(m.to_domain() for m in self.mice),
            enemies=tuple(e.to_domain() for e in self.enemy),
            traps=tuple(t.to_domain() for t in self.traps),
            moves=tuple(mv.to_domain() for mv in self.moves),
        )