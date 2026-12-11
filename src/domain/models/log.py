from datetime import datetime
from dataclasses import dataclass


@dataclass(frozen=True)
class LogMessage:
    time: datetime
    message: str
