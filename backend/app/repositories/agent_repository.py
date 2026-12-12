from sqlalchemy import String, cast, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert

from app.core.exceptions import NotFoundError
from app.models import (
    AgentRun,
    AgentRunStatus,
    AudioAsset,
    ChildAccess,
    ChildProfile,
    CommunicationEvent,
    CommunicationGoal,
    Exercise,
    ExerciseSession,
    ExerciseStatus,
    GoalStatus,
    LearningPlan,
    ReviewStatus,
    SocialStory,
    User,
    Vocabulary,
)
from app.repositories.base_repository import BaseRepository

WORK = (AgentRunStatus.QUEUED, AgentRunStatus.RUNNING, AgentRunStatus.PUBLISHING)


class AgentRepository(BaseRepository[AgentRun]):
    model = AgentRun

    async def run(self, rid, lock=False):
        stmt = select(AgentRun).where(AgentRun.id == rid, AgentRun.agent_name == "personalization")
        run = await self.session.scalar(stmt.with_for_update() if lock else stmt)
        if not run:
            raise NotFoundError()
        return run

    async def candidate(self):
        stmt = (
            select(AgentRun.id)
            .where(AgentRun.agent_name == "personalization", AgentRun.status.in_(WORK))
            .order_by(AgentRun.updated_at)
            .limit(16)
        )
        for rid in await self.session.scalars(stmt):
            if await self.session.scalar(
                text("select pg_try_advisory_xact_lock(:k)"), {"k": rid.int >> 65}
            ):
                return rid

    async def actor(self, uid, cid, lock=False):
        stmt = (
            select(User)
            .join(ChildAccess, ChildAccess.user_id == User.id)
            .join(ChildProfile, ChildProfile.id == ChildAccess.child_id)
            .where(
                User.id == uid,
                User.deleted_at.is_(None),
                ChildAccess.child_id == cid,
                ChildAccess.deleted_at.is_(None),
                ChildProfile.deleted_at.is_(None),
            )
        )
        user = await self.session.scalar(stmt.with_for_update() if lock else stmt)
        if not user:
            raise NotFoundError()
        return user

    async def vocabulary(self, cid, lock=False):
        stmt = (
            select(Vocabulary)
            .where(
                or_(Vocabulary.child_id == cid, Vocabulary.child_id.is_(None)),
                Vocabulary.deleted_at.is_(None),
                Vocabulary.language == "aeb",
            )
            .order_by(Vocabulary.child_id.nulls_first(), Vocabulary.sort_order)
        )
        return {
            v.text: v
            for v in await self.session.scalars(stmt.with_for_update(read=True) if lock else stmt)
        }

    async def activity(self, cid, name):
        event = CommunicationEvent
        ex = ExerciseSession
        queries = {
            "get_active_goals": select(CommunicationGoal.title)
            .where(
                CommunicationGoal.child_id == cid,
                CommunicationGoal.status == GoalStatus.ACTIVE,
                CommunicationGoal.deleted_at.is_(None),
            )
            .order_by(CommunicationGoal.created_at.desc(), CommunicationGoal.id.desc()),
            "get_communication_history": select(
                event.event_type, event.occurred_at, event.vocabulary_id
            )
            .where(event.child_id == cid)
            .order_by(event.occurred_at.desc()),
            "get_exercise_history": select(
                ex.exercise_id, ex.score, ex.ended_at, ex.result["hints"].label("hints")
            )
            .where(ex.child_id == cid)
            .order_by(ex.started_at.desc()),
            "get_vocabulary_usage": select(event.vocabulary_id, func.count().label("uses"))
            .where(event.child_id == cid, event.vocabulary_id.is_not(None))
            .group_by(event.vocabulary_id)
            .order_by(func.count().desc()),
            "get_activity_statistics": select(event.event_type, func.count().label("count"))
            .where(event.child_id == cid)
            .group_by(event.event_type),
            "get_exercise_statistics": select(
                func.count().label("attempts"),
                func.count(ex.ended_at).label("finished"),
                func.avg(ex.score).label("mean_score"),
            ).where(ex.child_id == cid),
        }
        return [dict(r) for r in (await self.session.execute(queries[name].limit(30))).mappings()]

    async def grant(self, cid, key):
        stmt = insert(AudioAsset).values(child_id=cid, cache_key=key).on_conflict_do_nothing()
        await self.session.execute(stmt)
        return await self.session.scalar(
            select(AudioAsset.id).where(AudioAsset.child_id == cid, AudioAsset.cache_key == key)
        )

    def _published(self, cid, kind):
        if kind == "stories":
            resource = SocialStory
            active = ReviewStatus.APPROVED
            linked = SocialStory.agent_run_id == LearningPlan.agent_run_id
        else:
            resource = Exercise
            active = ExerciseStatus.ACTIVE
            linked = Exercise.learning_plan_id == LearningPlan.id
        return (
            select(LearningPlan)
            .join(resource, linked)
            .where(
                resource.child_id == cid,
                resource.status == active,
                resource.deleted_at.is_(None),
                cast(resource.id, String) == LearningPlan.plan[kind][0]["id"].astext,
                LearningPlan.child_id == cid,
                LearningPlan.deleted_at.is_(None),
                LearningPlan.status == ReviewStatus.APPROVED,
                func.jsonb_array_length(LearningPlan.plan[kind]) > 0,
            )
            .order_by(LearningPlan.created_at.desc(), LearningPlan.id)
        )

    async def approved_exercise(self, cid, exercise_id):
        stmt = self._published(cid, "exercises").where(Exercise.id == exercise_id)
        plan = await self.session.scalar(stmt)
        if not plan:
            raise NotFoundError()
        return plan.plan["exercises"][0]

    async def published(self, cid, kind, params):
        rows, total = await self._page(self._published(cid, kind), params)
        return [r.plan[kind][0] for r in rows], total
