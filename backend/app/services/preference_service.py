"""Extract proposals from published work. Only a separate human action can activate one."""

import json
import logging
from datetime import UTC, datetime
from uuid import UUID

from langchain_core.messages import HumanMessage
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.ai_engineering import factory, preferences
from app.ai_engineering.context import Scope
from app.ai_engineering.context_controls import redact
from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError
from app.db.session import SessionLocal
from app.models import AgentRunStatus, Approval, ApprovalStatus, LearningPlan, ReviewStatus
from app.models import PreferenceMemory as Memory
from app.repositories.agent_repository import AgentRepository

log = logging.getLogger(__name__)


async def list_entries(db, scope):
    await scope.authorize(db)
    return list(
        await db.scalars(
            select(Memory)
            .where(Memory.child_id == scope.child, Memory.status.in_(("pending", "approved")))
            .order_by(Memory.created_at.desc())
        )
    )


async def review(db, scope, mid, action):
    await scope.authorize(db, True)
    row = await db.scalar(
        select(Memory).where(Memory.id == mid, Memory.child_id == scope.child).with_for_update()
    )
    if not row:
        raise NotFoundError()
    if row.status != ("approved" if action == "revoke" else "pending"):
        raise ConflictError("Preference already reviewed")
    if action == "approve":
        previous = await db.scalar(
            select(Memory)
            .where(
                Memory.child_id == scope.child,
                Memory.topic == row.topic,
                Memory.aspect == row.aspect,
                Memory.status == "approved",
            )
            .with_for_update()
        )
        if previous:
            previous.status = "revoked"
            await db.flush()
    row.status = {"approve": "approved", "reject": "rejected", "revoke": "revoked"}[action]
    row.reviewed_by = scope.actor
    row.reviewed_at = datetime.now(UTC)
    await db.commit()
    return row


async def recall(scope, goal):
    # Never cache a grant or a preference. A revocation takes effect on the next invocation.
    async with SessionLocal() as db:
        rows = [r for r in await list_entries(db, scope) if r.status == "approved"]
    topics = {"general"}
    hit = False
    if any(r.topic != "general" for r in rows):
        try:
            result, hit = await preferences.rank(redact(goal), partition=str(scope.child))
        except Exception as exc:  # noqa: BLE001 - only local embedding errors can fall back
            log.warning("Local embedding lookup unavailable (%s)", type(exc).__name__)
            return {r.aspect: r.value for r in rows if r.topic == "general"}, False
        if result["score"] >= settings.MEMORY_MIN_SCORE:
            topics.add(result["topic"])
    selected = {r.aspect: r.value for r in rows if r.topic == "general"}
    selected.update({r.aspect: r.value for r in rows if r.topic != "general" and r.topic in topics})
    return selected, hit


async def evidence(db, scope, rid):
    await scope.authorize(db)
    run = await AgentRepository(db).run(rid)
    if run.child_id != scope.child:
        raise NotFoundError()
    if run.status != AgentRunStatus.COMPLETED:
        raise ConflictError("Only published work can inform preferences")
    plans = list(
        await db.scalars(
            select(LearningPlan)
            .where(
                LearningPlan.child_id == scope.child,
                LearningPlan.status == ReviewStatus.APPROVED,
                LearningPlan.deleted_at.is_(None),
            )
            .order_by((LearningPlan.agent_run_id == rid).desc(), LearningPlan.created_at.desc())
            .limit(3)
        )
    )
    if not plans or plans[0].agent_run_id != rid:
        raise ConflictError("Approved plan unavailable")
    comments = list(
        await db.scalars(
            select(Approval.comment)
            .where(
                Approval.agent_run_id == rid,
                Approval.child_id == scope.child,
                Approval.status.in_([ApprovalStatus.APPROVED, ApprovalStatus.REJECTED]),
                Approval.comment != "",
            )
            .order_by(Approval.decided_at.desc())
            .limit(4)
        )
    )
    if not comments and len(plans) < 2:
        return []
    # Omit profile fields, media and IDs. Free text may still contain names.
    items = [
        {
            "approved_objective": redact(p.plan["objective"]),
            "page_counts": [len(s["pages"]) for s in p.plan["stories"]],
            "choice_counts": [len(e["choices"]) for e in p.plan["exercises"]],
        }
        for p in reversed(plans)
    ]
    items.extend({"caregiver_feedback": redact(c)} for c in reversed(comments))
    return [
        HumanMessage(content=json.dumps(x, ensure_ascii=False), id=str(i))
        for i, x in enumerate(items)
    ]


async def propose(scope: Scope, rid: UUID):
    if not settings.AGENT_MEMORY_ENABLED:
        return
    async with SessionLocal() as db:
        messages = await evidence(db, scope, rid)
        if not messages:
            return
        rows = await list_entries(db, scope)
        existing = [
            (str(i), preferences.Preference(topic=r.topic, value=r.value))
            for i, r in enumerate(rows)
            if r.status == "approved"
        ]
    async with factory.memory_model() as model:
        proposals = await preferences.extract(model, messages, existing)
    async with SessionLocal.begin() as db:
        await scope.authorize(db, True)
        # Recheck publication and scope after network I/O.
        await evidence(db, scope, rid)
        known = {(r.topic, r.value) for r in await list_entries(db, scope)}
        for pref in proposals[:3]:
            if (pref.topic, pref.value) not in known:
                await db.execute(
                    insert(Memory)
                    .values(
                        child_id=scope.child,
                        source_run_id=rid,
                        topic=pref.topic,
                        aspect=preferences.ASPECT[pref.value],
                        value=pref.value,
                    )
                    .on_conflict_do_nothing()
                )


async def after_publication(scope, rid):
    try:
        await propose(scope, rid)
    except Exception as exc:  # noqa: BLE001 - optional work cannot roll back a published plan
        log.warning("Preference extraction skipped (%s)", type(exc).__name__)
