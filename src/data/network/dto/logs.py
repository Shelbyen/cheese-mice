from datetime import datetime

from pydantic import BaseModel, ConfigDict

from domain.models.log import LogMessage


class LogMessageDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    time: datetime
    message: str

    def to_domain(self) -> LogMessage:
        return LogMessage(
            time=self.time,
            message=self.message,
        )
