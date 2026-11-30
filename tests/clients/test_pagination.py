import uuid
from datetime import UTC, datetime

import pytest

from app.clients.exceptions import InvalidCursorError
from app.clients.pagination import ClientsCursor, decode_cursor, encode_cursor


def test_cursor_round_trip_keeps_microseconds_and_timezone() -> None:
    cursor = ClientsCursor(datetime(2026, 11, 30, 10, 0, 0, 123456, tzinfo=UTC), uuid.uuid4())

    assert decode_cursor(encode_cursor(cursor)) == cursor


@pytest.mark.parametrize(
    "value",
    [
        "not base64 !",
        "bm8gc2VwYXJhdG9y",  # "no separator"
        encode_cursor(ClientsCursor(datetime(2026, 1, 1, tzinfo=UTC), uuid.uuid4())) + "AAAA",
    ],
)
def test_decode_cursor_malformed_raises_invalid_cursor(value: str) -> None:
    with pytest.raises(InvalidCursorError):
        decode_cursor(value)


def test_decode_cursor_naive_timestamp_raises_invalid_cursor() -> None:
    naive = ClientsCursor(datetime(2026, 1, 1), uuid.uuid4())  # naive on purpose

    with pytest.raises(InvalidCursorError):
        decode_cursor(encode_cursor(naive))
