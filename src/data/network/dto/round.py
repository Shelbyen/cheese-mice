from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from domain.models.round import Round, RoundStatus, RoundsEvent


class RoundDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    name: str
    status: str = ""
    start_at: datetime = Field(alias="startAt")
    end_at: datetime = Field(alias="endAt")
    duration: int = 0
    repeat: int = 0

    def to_domain(self) -> Round:
        normalized = self.status.lower()
        status = next(
            (s for s in RoundStatus if s.value == normalized),
            RoundStatus.Unknown
        )

        return Round(
            name=self.name,
            status=status,
            start_at=self.start_at,
            end_at=self.end_at,
            duration=self.duration,
            repeat=self.repeat,
        )


class RoundsEventDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    event_id: str = Field(alias="eventId")
    now: datetime
    rounds: list[RoundDto] = Field(default_factory=list)

    def to_domain(self) -> RoundsEvent:
        return RoundsEvent(
            event_id=self.event_id,
            now=self.now,
            rounds=tuple(r.to_domain() for r in self.rounds),
        )