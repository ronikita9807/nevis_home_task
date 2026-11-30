"""Keyset pagination of an advisor's client list: newest first, opaque cursor.

The cursor carries only `(created_at, id)` of the last client on a page: no personal data
ends up in URLs or access logs, unlike a cursor over names.
"""

import base64
import binascii
import uuid
from dataclasses import dataclass
from datetime import datetime

from app.clients.exceptions import InvalidCursorError

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
_SEPARATOR = "|"


@dataclass(frozen=True, slots=True)
class ClientsCursor:
    """Position after which the next page starts (in `created_at DESC, id DESC` order)."""

    created_at: datetime
    id: uuid.UUID


def encode_cursor(cursor: ClientsCursor) -> str:
    raw = f"{cursor.created_at.isoformat()}{_SEPARATOR}{cursor.id}"
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(value: str) -> ClientsCursor:
    """Parse a cursor from `next_cursor`. Raises `InvalidCursorError` on anything else."""
    try:
        raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)).decode()
        created_at, client_id = raw.split(_SEPARATOR)
        cursor = ClientsCursor(datetime.fromisoformat(created_at), uuid.UUID(client_id))
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise InvalidCursorError from exc
    if cursor.created_at.tzinfo is None:
        # Compared with a timestamptz column: a naive value would shift by the session zone.
        raise InvalidCursorError
    return cursor
