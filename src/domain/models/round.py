from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum, auto
from typing import Tuple


class RoundStatus(StrEnum):
    Active = "active"
    Finished = "finished"
    Pending = "pending"
    Unknown = auto()

@dataclass(frozen=True)
class Round:
    name: str
    status: RoundStatus
    start_at: datetime
    end_at: datetime

    """duration in seconds"""
    duration: int
    repeat: int

@dataclass(frozen=True)
class RoundsEvent:
    event_id: str
    now: datetime
    rounds: Tuple[Round, ...]
