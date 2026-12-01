import asyncio
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from tests.helpers import ADVISOR_A, migrate

REVISION_BEFORE_STATUS = "0007"


async def _execute(database_url: str, sql: str, **params: object) -> object | None:
    """Run one statement; return the first column of its first row, if it returns rows."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            result = await connection.execute(text(sql), params)
            return result.scalar() if result.returns_rows else None
    finally:
        await engine.dispose()


def test_status_migration_marks_existing_clients_active(migrated_database_url: str) -> None:
    client_id = uuid.uuid4()
    migrate(migrated_database_url, REVISION_BEFORE_STATUS, downgrade=True)
    try:
        asyncio.run(
            _execute(
                migrated_database_url,
                "INSERT INTO clients (id, advisor_id, first_name, last_name, email)"
                " VALUES (:id, :advisor_id, 'Old', 'Client', 'old@example.com')",
                id=client_id,
                advisor_id=ADVISOR_A,
            )
        )
    finally:
        migrate(migrated_database_url, "head")

    status = asyncio.run(
        _execute(migrated_database_url, "SELECT status FROM clients WHERE id = :id", id=client_id)
    )
    # Leave the shared database as other tests expect it: empty.
    asyncio.run(_execute(migrated_database_url, "DELETE FROM clients WHERE id = :id", id=client_id))

    assert status == "active"
