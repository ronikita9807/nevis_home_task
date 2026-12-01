"""Test helpers shared across modules."""

import os
import uuid
from pathlib import Path

from alembic import command
from alembic.config import Config

ADVISOR_A = uuid.UUID("a1a1a1a1-0000-4000-8000-000000000001")
ADVISOR_B = uuid.UUID("b2b2b2b2-0000-4000-8000-000000000002")

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def as_advisor(advisor_id: uuid.UUID) -> dict[str, str]:
    return {"X-Advisor-Id": str(advisor_id)}


def migrate(database_url: str, revision: str, *, downgrade: bool = False) -> None:
    """Run Alembic against `database_url` (it reads the URL from settings, i.e. the env).

    Synchronous on purpose: the Alembic environment starts its own event loop.
    """
    alembic_config = Config(PROJECT_ROOT / "alembic.ini")
    alembic_config.attributes["configure_logger"] = False
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    try:
        if downgrade:
            command.downgrade(alembic_config, revision)
        else:
            command.upgrade(alembic_config, revision)
    finally:
        if previous is None:
            del os.environ["DATABASE_URL"]
        else:
            os.environ["DATABASE_URL"] = previous
