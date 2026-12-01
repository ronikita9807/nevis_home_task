"""Read-side outputs of the clients module."""

import uuid
from typing import Self

from app.clients.domain import Client, ClientStatus
from app.shared.domain import BaseDTO


class ClientDTO(BaseDTO):
    """`Client` schema from the spec (plus `status`). The owning advisor is not exposed."""

    id: uuid.UUID
    first_name: str
    last_name: str
    email: str
    description: str | None
    social_links: list[str]
    status: ClientStatus

    @classmethod
    def from_domain(cls, client: Client) -> Self:
        return cls(
            id=client.id,
            first_name=client.first_name,
            last_name=client.last_name,
            email=client.email,
            description=client.description,
            social_links=list(client.social_links),
            status=client.status,
        )


class ClientStatusDTO(BaseDTO):
    """The status sub-resource of a client."""

    status: ClientStatus


class ClientsPageDTO(BaseDTO):
    """One page of the advisor's clients, newest first."""

    items: list[ClientDTO]
    # Pass as `cursor` to get the next page; null on the last page.
    next_cursor: str | None
