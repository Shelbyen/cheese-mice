from abc import ABC, abstractmethod
from typing import List, NoReturn

from domain.models.action import Action, MiceAction
from domain.models.arena_view import ArenaView
from domain.models.log import LogMessage
from domain.models.round import RoundsEvent

"""
GET /api/arena — получить состояние отряда
POST /api/move — отправить действия на ход
GET /api/logs — прочитать журнал команды
GET /api/rounds — получить расписание раундов
TOKEN - 47f66c60-5096-41fe-82e4-ba5bed582962
"""
class DatsClient(ABC):
    @abstractmethod
    def get_arena(self) -> ArenaView: ...

    @abstractmethod
    def move(self, turn_number: int, round_id: str, actions: List[MiceAction]) -> NoReturn: ...

    @abstractmethod
    def recall(self, turn_number: int, round_id: str) -> NoReturn: ...

    @abstractmethod
    def get_logs(self) -> List[LogMessage]: ...

    @abstractmethod
    def get_rounds_schedule(self) -> RoundsEvent: ...
