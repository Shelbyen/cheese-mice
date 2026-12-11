class DatsError(Exception):
    """Base exception for DatsEscape domain and client failures."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        round_id: str | None = None,
        turn_no: int | None = None,
        raw_body: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.round_id = round_id
        self.turn_no = turn_no
        self.raw_body = raw_body

    def __str__(self) -> str:
        parts = [self.message]
        meta: list[str] = []
        if self.status_code is not None:
            meta.append(f"status={self.status_code}")
        if self.round_id is not None:
            meta.append(f"round={self.round_id}")
        if self.turn_no is not None:
            meta.append(f"turn={self.turn_no}")
        if meta:
            parts.append(f"({', '.join(meta)})")
        return " ".join(parts)


class AuthError(DatsError):
    """Authentication or authorization failure (e.g., 401/403)."""


class RateLimitError(DatsError):
    """Request rate limit exceeded (429 or client RPS guard)."""


class TurnConflictError(DatsError):
    """Round/turn mismatch, stale turn, or command already queued."""


class BadRequestError(DatsError):
    """Malformed request or server-side command validation error."""


class TransportError(DatsError):
    """Network timeout, connection error, or 5xx gateway/server failure."""


class ProtocolDecodeError(DatsError):
    """Failed to decode or map response payload into domain models."""