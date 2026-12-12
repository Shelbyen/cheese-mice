from typing import List, Any
from urllib.parse import urljoin

import requests
from pydantic import ValidationError, TypeAdapter
from pyrate_limiter import Duration, limiter_factory
from requests import Response

from data.network.dto.arena import ArenaViewDto
from data.network.dto.logs import LogMessageDto
from data.network.dto.round import RoundsEventDto
from domain import DatsClient
from domain.models.action import MiceAction, Move, Turn, Heal, Dash
from domain.models.arena_view import ArenaView
from domain.models.errors import (
    ProtocolDecodeError,
    AuthError,
    RateLimitError,
    TransportError, BadRequestError,
)
from domain.models.log import LogMessage
from domain.models.round import RoundsEvent

_LOG_LIST_ADAPTER = TypeAdapter(list[LogMessageDto])

DATS_API_KEY = "dats-api"
dats_api_limiter = limiter_factory.create_inmemory_limiter(
    rate_per_duration=3,
    duration=Duration.SECOND,
)


def _action_to_dict(action: MiceAction) -> dict[str, Any]:
    match action:
        case Move(mice_id=mice_id, path=path):
            return {
                "id": mice_id,
                "path": [[c.x, c.y] for c in path],
            }
        case Turn(mice_id=mice_id, facing=facing):
            return {
                "id": mice_id,
                "facing": facing.value,
            }
        case Heal(mice_id=mice_id, count=count):
            return {
                "id": mice_id,
                "heal": count,
            }
        case Dash(mice_id=mice_id, boost=boost, target_id=target_id, path=path):
            return {
                "id": mice_id,
                "target": target_id,
                "path": [[c.x, c.y] for c in path],
                "boost": boost,
            }
        case _:
            raise TypeError(f"Unsupported action type: {type(action).__name__}")


"""
GET /api/arena — получить состояние отряда
POST /api/move — отправить действия на ход
GET /api/logs — прочитать журнал команды
GET /api/rounds — получить расписание раундов
"""
class HttpDatsClient(DatsClient):
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 5.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update({
            "X-Auth-Token": self.token,
            "Accept": "application/json",
        })

    def _build_url(self, method: str) -> str:
        return urljoin(f"{self.base_url}/", method.lstrip("/"))

    def _handle_status(self, response: Response, method: str):
        code = response.status_code
        if 200 <= code < 300:
            return
        if code in (401, 403):
            raise AuthError(f"Auth failed on {method}", status_code=code, raw_body=response.text)
        if code == 429:
            raise RateLimitError(f"Rate limit on {method}", status_code=code, raw_body=response.text)
        if code >= 500:
            raise TransportError(f"Server error on {method}", status_code=code, raw_body=response.text)
        raise BadRequestError(f"Client error on {method}: {response.text}", status_code=code, raw_body=response.text)

    def _safe_get(self, method: str) -> Any:
        dats_api_limiter.try_acquire(DATS_API_KEY)
        url = self._build_url(method)
        try:
            response = self._session.get(url, timeout=self.timeout)
        except requests.RequestException as exc:
            raise TransportError(f"Network error on GET {method}: {exc}") from exc

        self._handle_status(response, f"GET {method}")

        try:
            return response.json()
        except ValueError as exc:
            raise ProtocolDecodeError(
                f"Invalid JSON from GET {method}",
                status_code=response.status_code,
                raw_body=response.text,
            ) from exc

    def _safe_post(self, method: str, data: dict[str, Any]) -> None:
        dats_api_limiter.try_acquire(DATS_API_KEY)
        url = self._build_url(method)
        try:
            response = self._session.post(url, json=data, timeout=self.timeout)
        except requests.RequestException as exc:
            raise TransportError(f"Network error on POST {method}: {exc}") from exc

        self._handle_status(response, f"POST {method}")

        if not response.text.strip():
            return

        try:
            body = response.json()
        except ValueError:
            return

        if isinstance(body, dict):
            errors = body.get("errors")
            if errors:
                raise BadRequestError(
                    "; ".join(str(e) for e in errors),
                    status_code=response.status_code,
                    raw_body=response.text,
                )

    def get_arena(self) -> ArenaView:
        response = self._safe_get("/api/arena")
        try:
            dto = ArenaViewDto.model_validate(response)
            return dto.to_domain()
        except ValidationError as exc:
            raise ProtocolDecodeError(
                f"Invalid arena payload: {exc}",
                raw_body=str(response),
            ) from exc

    def move(
        self,
        turn_number: int,
        round_id: str,
        actions: List[MiceAction],
    ):
        payload = {
            "roundId": round_id,
            "turnNo": turn_number,
            "mice": [_action_to_dict(a) for a in actions],
        }
        self._safe_post("/api/move", payload)

    def recall(self, turn_number: int, round_id: str):
        payload = {
            "roundId": round_id,
            "turnNo": turn_number,
            "recall": True,
        }
        self._safe_post("/api/move", payload)

    def get_logs(self) -> List[LogMessage]:
        response = self._safe_get("/api/logs")
        try:
            dtos = _LOG_LIST_ADAPTER.validate_python(response)
            return [item.to_domain() for item in dtos]
        except ValidationError as err:
            raise ProtocolDecodeError(
                f"Invalid logs payload: {err}",
                raw_body=str(response)
            ) from err

    def get_rounds_schedule(self) -> RoundsEvent:
        response = self._safe_get("/api/rounds")
        try:
            dto = RoundsEventDto.model_validate(response)
            return dto.to_domain()
        except ValidationError as exc:
            raise ProtocolDecodeError(f"Invalid rounds payload: {exc}", raw_body=str(response)) from exc
