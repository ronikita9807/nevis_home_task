"""PostgreSQL read queries of the clients module."""

import uuid

from sqlalchemy import select, tuple_

from app.clients.domain import ClientStatus
from app.clients.dto import ClientDTO, ClientsPageDTO
from app.clients.infra.orm import ClientRow
from app.clients.pagination import ClientsCursor, encode_cursor
from app.shared.db import Database


class PostgreSQLClientsQueryService:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def list_clients(
        self, advisor_id: uuid.UUID, limit: int, after: ClientsCursor | None
    ) -> ClientsPageDTO:
        # Only the columns of the response: the description embedding is not loaded.
        statement = (
            select(
                ClientRow.id,
                ClientRow.first_name,
                ClientRow.last_name,
                ClientRow.email,
                ClientRow.description,
                ClientRow.social_links,
                ClientRow.status,
                ClientRow.created_at,
            )
            .where(ClientRow.visible_to(advisor_id))
            .order_by(ClientRow.created_at.desc(), ClientRow.id.desc())
            # One extra row tells whether a next page exists.
            .limit(limit + 1)
        )
        if after is not None:
            statement = statement.where(
                tuple_(ClientRow.created_at, ClientRow.id) < tuple_(after.created_at, after.id)
            )
        async with self._database.session() as session:
            rows = (await session.execute(statement)).all()

        page, has_more = rows[:limit], len(rows) > limit
        items = [
            ClientDTO(
                id=row.id,
                first_name=row.first_name,
                last_name=row.last_name,
                email=row.email,
                description=row.description,
                social_links=list(row.social_links),
                status=ClientStatus(row.status),
            )
            for row in page
        ]
        next_cursor = (
            encode_cursor(ClientsCursor(page[-1].created_at, page[-1].id)) if has_more else None
        )
        return ClientsPageDTO(items=items, next_cursor=next_cursor)
