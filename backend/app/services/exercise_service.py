"""Store cumulative round progress so retries cannot double count or undo a success."""

from datetime import UTC, datetime
from uuid import uuid5

from sqlalchemy.dialects.postgresql import insert

from app.core.exceptions import ConflictError, UnprocessableError
from app.models.exercise import Exercise, ExerciseSession, ExerciseStatus, ExerciseType
from app.repositories.agent_repository import AgentRepository
from app.services.authorization import RECORD_EVENT_ROLES, require_child_role


async def record_round(db, user, cid, body):
    await require_child_role(db, user, cid, RECORD_EVENT_ROLES)
    exercise_id = body.exercise_id
    if exercise_id:
        exercise = await AgentRepository(db).approved_exercise(cid, exercise_id)
        if (
            len(exercise["choices"]) != body.choice_count
            or exercise["correct_choice_index"] != body.correct_index
        ):
            raise UnprocessableError("Choices differ from the approved exercise")
    else:
        # Built-in practice has no plan. Keep it separate from published material.
        exercise_id = uuid5(cid, "free-practice")
        await db.execute(
            insert(Exercise)
            .values(
                id=exercise_id,
                child_id=cid,
                title="Free practice",
                exercise_type=ExerciseType.FREE_PRACTICE,
                status=ExerciseStatus.ACTIVE,
            )
            .on_conflict_do_nothing(index_elements=[Exercise.id])
        )

    sid = uuid5(cid, f"{user.id}:{body.session_id}")
    await db.execute(
        insert(ExerciseSession)
        .values(
            id=sid,
            exercise_id=exercise_id,
            child_id=cid,
            conducted_by_user_id=user.id,
            started_at=datetime.now(UTC),
        )
        .on_conflict_do_nothing(index_elements=[ExerciseSession.id])
    )
    session = await db.get(ExerciseSession, sid, with_for_update=True)
    previous = session.result
    picks = body.picks
    old = previous.get("picks", [])
    shared = min(len(old), len(picks))
    if (
        session.exercise_id != exercise_id
        or old[:shared] != picks[:shared]
        or previous.get("choice_count", body.choice_count) != body.choice_count
        or previous.get("correct_index", body.correct_index) != body.correct_index
    ):
        raise ConflictError("Round does not match earlier progress")
    if len(picks) > len(old):
        correct = picks[-1] == body.correct_index
        misses = len(picks) - int(correct)
        session.result = {
            "picks": picks,
            "correct_index": body.correct_index,
            "choice_count": body.choice_count,
            "hints": misses,
        }
        if correct:
            session.ended_at = datetime.now(UTC)
            session.score = float(misses == 0)
    await db.commit()
