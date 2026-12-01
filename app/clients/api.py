"""HTTP endpoints of the clients module."""

import uuid
from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.clients.commands import CreateClientCommand, UpdateClientStatusCommand
from app.clients.dto import ClientDTO, ClientsPageDTO, ClientStatusDTO
from app.clients.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, decode_cursor
from app.clients.ports import ClientsQueryService
from app.clients.service import ClientsService
from app.containers import ApplicationContainer
from app.shared.problems import problem_responses
from app.shared.security import AdvisorId, require_service_key

router = APIRouter(
    prefix="/clients",
    tags=["clients"],
    dependencies=[Depends(require_service_key)],
    responses=problem_responses(
        status.HTTP_401_UNAUTHORIZED, status.HTTP_422_UNPROCESSABLE_CONTENT
    ),
)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Create a client",
    responses=problem_responses(status.HTTP_409_CONFLICT),
)
@inject
async def create_client(
    command: CreateClientCommand,
    advisor_id: AdvisorId,
    request: Request,
    response: Response,
    service: ClientsService = Depends(Provide[ApplicationContainer.clients_service]),  # noqa: B008
) -> ClientDTO:
    """Create a client owned by the calling advisor (`X-Advisor-Id`).

    The email is normalised to lower case and must be unique among the advisor's clients
    (409 otherwise). Other advisors may have a client with the same email: each advisor
    keeps their own record of a person.

    `status` is optional (extension of the spec) and defaults to `prospect`.
    """
    client = await service.create_client(advisor_id, command)
    response.headers["Location"] = str(request.url_for("get_client", client_id=client.id))
    return client


@router.get("", summary="List clients")
@inject
async def list_clients(
    advisor_id: AdvisorId,
    limit: Annotated[
        int, Query(ge=1, le=MAX_PAGE_SIZE, description="Maximum clients per page")
    ] = DEFAULT_PAGE_SIZE,
    cursor: Annotated[
        str | None,
        Query(max_length=256, description="`next_cursor` of the previous page"),
    ] = None,
    query: ClientsQueryService = Depends(Provide[ApplicationContainer.clients_query]),  # noqa: B008
) -> ClientsPageDTO:
    """List the calling advisor's clients, newest first (extension of the spec).

    Paginated by cursor: pass `next_cursor` of a page as `cursor` to get the next one;
    `next_cursor` is null on the last page. A malformed cursor returns 422.
    Clients created while paging appear only when listing again from the first page.
    """
    after = decode_cursor(cursor) if cursor is not None else None
    return await query.list_clients(advisor_id, limit, after)


@router.get(
    "/{client_id}",
    summary="Get a client",
    responses=problem_responses(status.HTTP_404_NOT_FOUND),
)
@inject
async def get_client(
    client_id: uuid.UUID,
    advisor_id: AdvisorId,
    service: ClientsService = Depends(Provide[ApplicationContainer.clients_service]),  # noqa: B008
) -> ClientDTO:
    """Return one of the calling advisor's clients.

    404 both when the client does not exist and when it belongs to another advisor.
    """
    return await service.get_client(advisor_id, client_id)


@router.patch(
    "/{client_id}/status",
    summary="Change a client's status",
    responses=problem_responses(status.HTTP_404_NOT_FOUND),
)
@inject
async def update_client_status(
    client_id: uuid.UUID,
    command: UpdateClientStatusCommand,
    advisor_id: AdvisorId,
    service: ClientsService = Depends(Provide[ApplicationContainer.clients_service]),  # noqa: B008
) -> ClientStatusDTO:
    """Set the status of one of the calling advisor's clients (extension of the spec).

    Any status may follow any other; setting the current status again is a no-op (idempotent).
    404 both when the client does not exist and when it belongs to another advisor.
    """
    return await service.update_client_status(advisor_id, client_id, command)
