"""Write-side inputs of the clients module (request bodies as defined by the spec)."""

from pydantic import ConfigDict, Field

from app.clients.domain import (
    ClientStatus,
    Description,
    NormalizedEmail,
    PersonName,
    SocialLinks,
)
from app.shared.domain import BaseCommand


class CreateClientCommand(BaseCommand):
    """Body of `POST /clients`. The owning advisor comes from `X-Advisor-Id`, not the body."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "first_name": "John",
                    "last_name": "Doe",
                    "email": "john.doe@neviswealth.com",
                    "description": "Senior software engineer, long-term growth investor.",
                    "social_links": ["https://www.linkedin.com/in/john-doe-example"],
                    "status": "prospect",
                }
            ]
        }
    )

    first_name: PersonName
    last_name: PersonName
    email: NormalizedEmail
    description: Description | None = None
    social_links: SocialLinks = Field(default_factory=list[str])
    # Extension of the spec: optional, so spec clients keep working; new clients are prospects.
    status: ClientStatus = ClientStatus.PROSPECT


class UpdateClientStatusCommand(BaseCommand):
    """Body of `PATCH /clients/{client_id}/status`."""

    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "active"}]})

    status: ClientStatus
