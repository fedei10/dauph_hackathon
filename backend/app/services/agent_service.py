"""Durable queue in AgentRun. One bounded consumer per FastAPI worker."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from uuid import UUID, uuid4, uuid5

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.types import Command
from langsmith import tracing_context
from opentelemetry import trace as otel_trace
from opentelemetry.trace import SpanKind
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy import select, text

from app.ai_engineering.context import Scope
from app.ai_engineering.graphs.personalization import build
from app.ai_engineering.pictures import generation_blocker
from app.ai_engineering.resources import unrelated_draft
from app.ai_engineering.tracing import tracer
from app.core.config import settings
from app.core.exceptions import ConflictError
from app.core.telemetry import current_traceparent, remote_context
from app.db.session import SessionLocal
from app.models import AgentRun, CommunicationGoal, GoalStatus
from app.models import AgentRunStatus as Status
from app.repositories.agent_repository import WORK, AgentRepository
from app.services.authorization import EDIT_ROLES, require_child_role
from app.services.learning_plan_service import Runtime, decide

log = logging.getLogger(__name__)


def response(run):
    output = run.output or {}
    unresolved = (output.get("plan") or {}).get("media_requirements")
    return {
        "run_id": run.id,
        "status": run.status,
        "error": run.error,
        **output,
        "needs_revision": run.status == Status.AWAITING_APPROVAL
        and unrelated_draft(output.get("plan") or {}),
        "media_blocker": generation_blocker() if unresolved else None,
    }


async def start(db, user, body):
    await require_child_role(db, user, body.child_id, EDIT_ROLES)
    thread = uuid4()
    if body.request_id:
        thread = uuid5(body.child_id, f"{user.id}:{body.request_id}")
        await db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": thread.int >> 65})
        existing = await db.scalar(
            select(AgentRun).where(
                AgentRun.thread_id == str(thread),
                AgentRun.child_id == body.child_id,
                AgentRun.triggered_by_user_id == user.id,
            )
        )
        if existing:
            if existing.input["goal"] != body.goal or existing.input["kind"] != body.kind:
                raise ConflictError("Request ID already used for another objective")
            return response(existing)
    goal = CommunicationGoal(
        child_id=body.child_id,
        title=body.goal[:200],
        description=body.goal,
        created_by_user_id=user.id,
        status=GoalStatus.PAUSED,
    )
    db.add(goal)
    await db.flush()
    run = AgentRun(
        child_id=body.child_id,
        triggered_by_user_id=user.id,
        agent_name="personalization",
        thread_id=str(thread),
        input={"goal": body.goal, "goal_id": str(goal.id), "kind": body.kind},
    )
    if traceparent := current_traceparent():
        run.input["traceparent"] = traceparent
    db.add(run)
    await db.commit()
    return response(run)


async def access(db, user, rid, action=None, body=None):
    run = await AgentRepository(db).run(rid, bool(action))
    await Scope(run.child_id, user.id).authorize(db, bool(action))
    if action:
        await decide(db, run, user.id, body.draft_version, action, body.feedback)
        await db.commit()
    return response(run)


async def execute(rid, saver, *, callbacks=None, model=None):
    async with SessionLocal.begin() as db:
        run = await AgentRepository(db).run(rid, True)
        if run.status not in WORK:
            return
        decision = run.input.get("decision")
        actor = UUID(decision["actor"]) if decision else run.triggered_by_user_id
        scope = Scope(run.child_id, actor)
        await scope.authorize(db)
        run.started_at = run.started_at or datetime.now(UTC)
        if run.status != Status.PUBLISHING:
            run.status = Status.RUNNING
    runtime = Runtime(rid, scope, model)
    graph = build(runtime, saver)
    if callbacks is None:
        callback = tracer(rid)
        callbacks = [callback] if callback else []
    cfg = {
        "configurable": {"thread_id": run.thread_id},
        "metadata": {"agent_run_id": str(rid)},
        "recursion_limit": 100,
        "callbacks": callbacks or [],
    }
    parent = remote_context(run.input.get("traceparent"))
    with otel_trace.get_tracer("kelma.agent").start_as_current_span(
        "agent.run",
        context=parent,
        kind=SpanKind.CONSUMER,
        attributes={
            "kelma.agent_run_id": str(rid),
            "kelma.thread_id": run.thread_id,
        },
    ):
        snap = await graph.aget_state(cfg)
        if not snap.values:
            if decision:
                raise ValueError("Missing checkpoint")
            arg = {
                "run_id": str(rid),
                "goal": run.input["goal"],
                "version": 1,
                "kind": run.input.get("kind", "practice"),
            }
        elif snap.interrupts:
            arg = (
                Command(resume=decision)
                if decision and decision["version"] == snap.values["version"]
                else None
            )
        else:
            arg = None
        # A crash may leave a durable interrupt before the SQL status update.
        if arg is not None or (snap.next and not snap.interrupts):
            # Prevent implicit environment tracing from bypassing the filtered callback.
            with tracing_context(enabled=False):
                await graph.ainvoke(arg, config=cfg, durability="sync")
            snap = await graph.aget_state(cfg)
            if settings.AGENT_MEMORY_ENABLED and snap.values.get("status") == "completed":
                from app.services.preference_service import after_publication

                await after_publication(scope, rid)
    async with SessionLocal.begin() as db:
        run = await AgentRepository(db).run(rid, True)
        if run.status == Status.COMPLETED:
            return
        if snap.values.get("status") == "failed":
            run.status = Status.FAILED
            run.finished_at = datetime.now(UTC)
            run.error = "Validation failed after bounded repair"
            run.output = {
                "issues": snap.values["errors"],
                "repair_attempts": max(0, snap.values["attempts"] - 1),
            }
            return
        if snap.interrupts and snap.values["version"] == run.output["draft_version"]:
            run.status = Status.AWAITING_APPROVAL
        elif snap.values.get("status") == "rejected":
            run.status = Status.REJECTED
            run.finished_at = datetime.now(UTC)
            goal = await db.get(CommunicationGoal, UUID(run.input["goal_id"]))
            goal.status = GoalStatus.ARCHIVED
        else:
            raise ValueError("Generation failed")


async def consume(saver):
    while True:
        try:
            async with SessionLocal.begin() as lease:
                rid = await AgentRepository(lease).candidate()
                if rid:
                    try:
                        await execute(rid, saver)
                    except Exception as e:  # noqa: BLE001 - isolate workflow failures
                        log.exception("Personalization run %s failed", rid)
                        async with SessionLocal.begin() as db:
                            run = await AgentRepository(db).run(rid, True)
                            if run.status in WORK:
                                run.status = Status.FAILED
                                run.error = f"Workflow failed ({type(e).__name__})"
                                run.finished_at = datetime.now(UTC)
                    continue
        except Exception as e:  # noqa: BLE001 - retry after a pool or queue failure
            log.exception("Agent queue unavailable (%s), retrying in 3s", type(e).__name__)
            await asyncio.sleep(3)
        await asyncio.sleep(0.3)


@asynccontextmanager
async def checkpoints():
    kw = {
        "host": settings.POSTGRES_HOST.get_secret_value(),
        "port": settings.POSTGRES_PORT,
        "user": settings.POSTGRES_USER.get_secret_value(),
        "password": settings.POSTGRES_PASSWORD.get_secret_value(),
        "dbname": settings.POSTGRES_DB.get_secret_value(),
        "sslmode": settings.POSTGRES_SSLMODE,
        "autocommit": True,
        "prepare_threshold": None,
        "row_factory": dict_row,
        "connect_timeout": 8,
        "options": "-c search_path=kelma_graph",
    }
    if not kw["host"] or not kw["user"]:
        raise RuntimeError("Configure POSTGRES_HOST and POSTGRES_USER before starting Kelma")
    async with AsyncConnectionPool(
        kwargs=kw, open=False, min_size=1, max_size=3, timeout=15
    ) as pool:
        async with pool.connection() as conn:
            await conn.execute("SELECT pg_advisory_lock(77123011)")
            try:
                await conn.execute("CREATE SCHEMA IF NOT EXISTS kelma_graph")
                await conn.execute("REVOKE ALL ON SCHEMA kelma_graph FROM PUBLIC")
                if (await (await conn.execute("select current_schema() as name")).fetchone())[
                    "name"
                ] != "kelma_graph":
                    raise RuntimeError("Use a direct or session-mode PostgreSQL connection")
                await AsyncPostgresSaver(conn).setup()
            finally:
                await conn.execute("SELECT pg_advisory_unlock(77123011)")
        yield AsyncPostgresSaver(pool)


@asynccontextmanager
async def lifespan(app):
    async with checkpoints() as saver:
        worker = asyncio.create_task(consume(saver))
        try:
            yield
        finally:
            worker.cancel()
            with suppress(asyncio.CancelledError):
                await worker
