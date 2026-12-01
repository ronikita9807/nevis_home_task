"""Ports of the clients module: what the service needs from the outside world."""

import uuid
from types import TracebackType
from typing import Protocol, Self

from app.clients.domain import Client, ClientStatus
from app.clients.dto import ClientsPageDTO
from app.clients.pagination import ClientsCursor


class ClientsRepository(Protocol):
    async def add(self, client: Client, description_embedding: list[float] | None) -> None:
        """Persist a new client (and the embedding of its description, if any).

        Raises `DuplicateClientEmailError` on a duplicate email.
        """
        ...

    async def get(self, advisor_id: uuid.UUID, client_id: uuid.UUID) -> Client:
        """Return the advisor's client. Raises `ClientNotFoundError` otherwise."""
        ...

    async def update_status(
        self, advisor_id: uuid.UUID, client_id: uuid.UUID, status: ClientStatus
    ) -> Client:
        """Set the status of the advisor's client and return the updated client.

        Raises `ClientNotFoundError` if the advisor has no such client.
        """
        ...


class ClientsQueryService(Protocol):
    async def list_clients(
        self, advisor_id: uuid.UUID, limit: int, after: ClientsCursor | None
    ) -> ClientsPageDTO:
        """The advisor's clients, newest first: up to `limit` after the cursor position."""
        ...


class ClientsUnitOfWork(Protocol):
    """One transaction: changes are applied by `commit()`, discarded on exit otherwise."""

    clients: ClientsRepository

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...
