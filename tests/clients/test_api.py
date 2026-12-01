import asyncio
import uuid
from typing import Any

import pytest
from fastapi import status
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.main import create_app
from app.shared.settings import Settings
from tests.helpers import ADVISOR_A, ADVISOR_B, as_advisor

JOHN: dict[str, Any] = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "John.Doe@NevisWealth.com",
    "description": "Long-term growth investor",
    "social_links": ["https://www.linkedin.com/in/john-doe-example"],
}


async def test_create_client_returns_201_with_location_and_normalized_email(
    client: AsyncClient,
) -> None:
    response = await client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_A))

    assert response.status_code == status.HTTP_201_CREATED
    body = response.json()
    assert body["email"] == "john.doe@neviswealth.com"
    assert body["first_name"] == "John"
    assert response.headers["Location"].endswith(f"/clients/{body['id']}")
    fetched = await client.get(response.headers["Location"], headers=as_advisor(ADVISOR_A))
    assert fetched.json() == body


async def test_create_client_with_only_required_fields_defaults_optional_ones(
    client: AsyncClient,
) -> None:
    payload = {"first_name": "Zoë", "last_name": "O'Brien", "email": "zoe@example.com"}

    response = await client.post("/clients", json=payload, headers=as_advisor(ADVISOR_A))

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["description"] is None
    assert response.json()["social_links"] == []
    assert response.json()["status"] == "prospect"


async def test_create_client_with_explicit_status_keeps_it(client: AsyncClient) -> None:
    response = await client.post(
        "/clients", json={**JOHN, "status": "active"}, headers=as_advisor(ADVISOR_A)
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["status"] == "active"


async def test_create_client_duplicate_email_for_same_advisor_returns_409(
    client: AsyncClient,
) -> None:
    await client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_A))
    duplicate = {**JOHN, "email": "john.doe@neviswealth.com"}  # differs only in case

    response = await client.post("/clients", json=duplicate, headers=as_advisor(ADVISOR_A))

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json()["code"] == "duplicate_client_email"


async def test_create_client_same_email_for_other_advisor_succeeds(client: AsyncClient) -> None:
    first = await client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_A))
    second = await client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_B))

    assert first.status_code == status.HTTP_201_CREATED
    assert second.status_code == status.HTTP_201_CREATED
    assert first.json()["id"] != second.json()["id"]


async def test_create_client_concurrent_duplicates_create_exactly_one(client: AsyncClient) -> None:
    responses = await asyncio.gather(
        *(client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_A)) for _ in range(5))
    )

    codes = sorted(r.status_code for r in responses)
    assert codes == [status.HTTP_201_CREATED] + [status.HTTP_409_CONFLICT] * 4


async def test_get_client_of_other_advisor_returns_404(client: AsyncClient) -> None:
    created = await client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_A))

    response = await client.get(f"/clients/{created.json()['id']}", headers=as_advisor(ADVISOR_B))

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["code"] == "client_not_found"


async def test_get_unknown_client_returns_404(client: AsyncClient) -> None:
    response = await client.get(f"/clients/{uuid.uuid4()}", headers=as_advisor(ADVISOR_A))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({**JOHN, "email": "not-an-email"}, "email"),
        ({**JOHN, "first_name": "   "}, "first_name"),
        ({k: v for k, v in JOHN.items() if k != "last_name"}, "last_name"),
        ({**JOHN, "social_links": ["x"] * 11}, "social_links"),
        ({**JOHN, "advisor_id": str(ADVISOR_B)}, "advisor_id"),
        ({**JOHN, "status": "archived"}, "status"),
    ],
    ids=[
        "invalid-email",
        "blank-name",
        "missing-last-name",
        "too-many-links",
        "advisor-in-body",
        "unknown-status",
    ],
)
async def test_create_client_invalid_payload_returns_422_problem(
    client: AsyncClient, payload: dict[str, Any], field: str
) -> None:
    response = await client.post("/clients", json=payload, headers=as_advisor(ADVISOR_A))

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert field in {str(part) for error in response.json()["errors"] for part in error["loc"]}


@pytest.mark.parametrize(
    "headers",
    [{}, {"X-Advisor-Id": "not-a-uuid"}],
    ids=["missing", "malformed"],
)
async def test_client_endpoints_without_valid_advisor_return_401(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    response = await client.post("/clients", json=JOHN, headers=headers)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.json()["code"] == "unauthorized"


@pytest.mark.parametrize(
    ("key", "expected"),
    [(None, 401), ("wrong", 401), ("s3cret", 201)],
    ids=["missing", "wrong", "valid"],
)
async def test_service_key_when_configured_is_enforced(
    settings: Settings, key: str | None, expected: int
) -> None:
    app = create_app(settings.model_copy(update={"api_key": SecretStr("s3cret")}))
    headers = as_advisor(ADVISOR_A) | ({"X-API-Key": key} if key else {})

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.post("/clients", json=JOHN, headers=headers)
    await app.state.container.database().dispose()

    assert response.status_code == expected


async def _create_clients(client: AsyncClient, advisor_id: uuid.UUID, count: int) -> list[str]:
    """Create clients one by one; return their ids, oldest first."""
    ids: list[str] = []
    for i in range(count):
        payload = {"first_name": "Client", "last_name": f"N{i}", "email": f"c{i}@example.com"}
        response = await client.post("/clients", json=payload, headers=as_advisor(advisor_id))
        ids.append(response.json()["id"])
    return ids


async def test_list_clients_pages_through_all_newest_first(client: AsyncClient) -> None:
    created = await _create_clients(client, ADVISOR_A, 5)

    seen: list[str] = []
    params: dict[str, str | int] = {"limit": 2}
    pages = 0
    while True:
        response = await client.get("/clients", params=params, headers=as_advisor(ADVISOR_A))
        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        seen += [item["id"] for item in body["items"]]
        pages += 1
        if body["next_cursor"] is None:
            break
        params = {"limit": 2, "cursor": body["next_cursor"]}

    assert seen == list(reversed(created))
    assert pages == 3


async def test_list_clients_exact_page_size_has_no_next_cursor(client: AsyncClient) -> None:
    await _create_clients(client, ADVISOR_A, 2)

    response = await client.get("/clients", params={"limit": 2}, headers=as_advisor(ADVISOR_A))

    assert len(response.json()["items"]) == 2
    assert response.json()["next_cursor"] is None


async def test_list_clients_shows_only_own_clients(client: AsyncClient) -> None:
    own = await _create_clients(client, ADVISOR_A, 1)
    await client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_B))

    response = await client.get("/clients", headers=as_advisor(ADVISOR_A))

    assert [item["id"] for item in response.json()["items"]] == own


async def test_list_clients_without_clients_returns_empty_page(client: AsyncClient) -> None:
    response = await client.get("/clients", headers=as_advisor(ADVISOR_A))

    assert response.json() == {"items": [], "next_cursor": None}


async def test_list_clients_malformed_cursor_returns_422(client: AsyncClient) -> None:
    response = await client.get(
        "/clients", params={"cursor": "garbage"}, headers=as_advisor(ADVISOR_A)
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert response.json()["code"] == "invalid_cursor"


async def test_update_client_status_changes_it_and_is_idempotent(client: AsyncClient) -> None:
    created = await client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_A))
    client_id = created.json()["id"]

    first = await client.patch(
        f"/clients/{client_id}/status", json={"status": "not_active"}, headers=as_advisor(ADVISOR_A)
    )
    again = await client.patch(
        f"/clients/{client_id}/status", json={"status": "not_active"}, headers=as_advisor(ADVISOR_A)
    )

    assert first.status_code == status.HTTP_200_OK
    assert first.json() == {"status": "not_active"}
    assert again.status_code == status.HTTP_200_OK
    fetched = await client.get(f"/clients/{client_id}", headers=as_advisor(ADVISOR_A))
    assert fetched.json()["status"] == "not_active"


async def test_update_status_of_other_advisors_client_returns_404_and_keeps_it(
    client: AsyncClient,
) -> None:
    created = await client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_A))
    client_id = created.json()["id"]

    response = await client.patch(
        f"/clients/{client_id}/status", json={"status": "active"}, headers=as_advisor(ADVISOR_B)
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["code"] == "client_not_found"
    fetched = await client.get(f"/clients/{client_id}", headers=as_advisor(ADVISOR_A))
    assert fetched.json()["status"] == "prospect"


async def test_update_status_of_unknown_client_returns_404(client: AsyncClient) -> None:
    response = await client.patch(
        f"/clients/{uuid.uuid4()}/status", json={"status": "active"}, headers=as_advisor(ADVISOR_A)
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.parametrize(
    "payload",
    [{"status": "archived"}, {}, {"status": "active", "email": "x@example.com"}],
    ids=["unknown-status", "missing-status", "extra-field"],
)
async def test_update_status_invalid_payload_returns_422(
    client: AsyncClient, payload: dict[str, Any]
) -> None:
    created = await client.post("/clients", json=JOHN, headers=as_advisor(ADVISOR_A))

    response = await client.patch(
        f"/clients/{created.json()['id']}/status", json=payload, headers=as_advisor(ADVISOR_A)
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
