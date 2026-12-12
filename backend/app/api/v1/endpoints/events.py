from fastapi import APIRouter, Response, status

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.common import ERROR_RESPONSES, ApiResponse, ok
from app.schemas.event import EventBatchCreate, EventBatchResult, EventCreate, EventResult
from app.services import event_service

router = APIRouter()

_ERRORS = {k: ERROR_RESPONSES[k] for k in (401, 403, 404, 422)}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[EventResult],
    responses={
        200: {"description": "Duplicate: this client_event_id was already recorded"},
        **_ERRORS,
    },
    summary="Record one communication event",
    description="Idempotent on (`child_id`, `client_event_id`): retrying returns **200** with "
    "`duplicate: true` and the original id instead of creating a second row. "
    "Requires the owner, caregiver or therapist role.",
)
async def record_event(body: EventCreate, user: CurrentUser, db: DbSession, response: Response):
    [result] = await event_service.ingest_events(db, user, [body])
    if result.duplicate:
        response.status_code = status.HTTP_200_OK
        return ok(result, "Event already recorded", status.HTTP_200_OK)
    return ok(result, "Event recorded", status.HTTP_201_CREATED)


@router.post(
    "/batch",
    response_model=ApiResponse[EventBatchResult],
    responses=_ERRORS,
    summary="Record up to 500 events at once (offline sync)",
    description="All-or-nothing validation: if any event is unauthorized or references a "
    "board/tile/vocabulary of another child, nothing is stored (the error names the index). "
    "Duplicates are reported per event, not rejected.",
)
async def record_events_batch(body: EventBatchCreate, user: CurrentUser, db: DbSession):
    results = await event_service.ingest_events(db, user, body.events)
    duplicates = sum(r.duplicate for r in results)
    batch = EventBatchResult(
        accepted=len(results) - duplicates, duplicates=duplicates, results=results
    )
    return ok(batch, f"{batch.accepted} recorded, {batch.duplicates} duplicates")
