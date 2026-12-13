"""Short, independent transactions around external graph operations."""

from copy import deepcopy
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update

from app.ai_engineering import factory, pictures
from app.ai_engineering.context import Scope
from app.ai_engineering.resources import ready, require_media, unrelated_draft, utterances
from app.core.exceptions import ConflictError
from app.db.session import SessionLocal
from app.models import AgentRunStatus as Status
from app.models import (
    Approval,
    ApprovalStatus,
    ApprovalSubjectType,
    BoardTile,
    CommunicationBoard,
    CommunicationGoal,
    Exercise,
    ExerciseStatus,
    ExerciseType,
    GoalStatus,
    LearningPlan,
    Pictogram,
    ReviewStatus,
    SocialStory,
    SocialStoryPage,
    Vocabulary,
)
from app.repositories.agent_repository import AgentRepository
from app.repositories.board_repository import TileRepository
from app.schemas.pictogram import PictogramRead
from app.services import board_service, pictogram_service, speech_service


async def review_rows(db, run, version):
    out = run.output or {}
    if out.get("draft_version") != version:
        raise ConflictError("Stale draft version")
    plan = await db.get(LearningPlan, UUID(out["draft_id"]), with_for_update=True)
    approval = await db.get(Approval, UUID(out["approval_id"]), with_for_update=True)
    if (
        not plan
        or plan.deleted_at
        or plan.status != ReviewStatus.PENDING_APPROVAL
        or plan.child_id != run.child_id
        or plan.agent_run_id != run.id
        or not approval
        or approval.child_id != run.child_id
        or approval.agent_run_id != run.id
        or approval.subject_id != plan.id
        or approval.subject_type != ApprovalSubjectType.LEARNING_PLAN
    ):
        raise ConflictError("Draft unavailable")
    if plan.plan != out["plan"]:
        raise ConflictError("Draft changed")
    return plan, approval


async def decide(db, run, actor, version, action, feedback):
    if run.status != Status.AWAITING_APPROVAL:
        raise ConflictError("Run is not awaiting review")
    plan, approval = await review_rows(db, run, version)
    if approval.status != ApprovalStatus.PENDING:
        raise ConflictError("Already reviewed")
    if action in ("approve", "complete-media") and unrelated_draft(plan.plan):
        raise ConflictError("The draft did not answer the goal. Revise or reject it.")
    if action == "complete-media":
        if reason := pictures.generation_blocker():
            raise ConflictError("Image generation unavailable", {"media_blocker": reason})
        if not plan.plan["media_requirements"]:
            raise ConflictError("No missing pictograms")
        run.status = Status.QUEUED
        run.input = {
            **run.input,
            "decision": {"version": version, "action": action, "feedback": "", "actor": str(actor)},
        }
        return
    if action == "approve":
        require_media(plan.plan)
        for w in plan.plan["reused_vocabulary"] + plan.plan["proposed_vocabulary"]:
            pic = await db.get(Pictogram, UUID(w["pictogram_id"]))
            if (
                not pictogram_service.usable(pic, run.child_id, run.id)
                or not ready(PictogramRead.model_validate(pic).model_dump())
                or (pic.object_key and not await pictogram_service.contents(pic))
            ):
                raise ConflictError("Symbol unavailable")
        approval.status = ApprovalStatus.APPROVED
        run.status = Status.PUBLISHING
    else:
        await db.execute(
            update(Pictogram)
            .where(
                Pictogram.child_id == run.child_id,
                Pictogram.review_status == "pending",
                Pictogram.manifest["run_id"].astext == str(run.id),
            )
            .values(review_status="rejected")
        )
        approval.status = ApprovalStatus.REJECTED
        plan.status = ReviewStatus.REJECTED if action == "reject" else ReviewStatus.ARCHIVED
        for item in plan.plan["stories"]:
            story = await db.get(SocialStory, UUID(item["id"]))
            story.status = plan.status
        for item in plan.plan["exercises"]:
            ex = await db.get(Exercise, UUID(item["id"]))
            ex.status = ExerciseStatus.ARCHIVED
        run.status = Status.QUEUED
    approval.decided_at = datetime.now(UTC)
    approval.decided_by_user_id = actor
    approval.comment = feedback
    run.input = {
        **run.input,
        "decision": {
            "version": version,
            "action": action,
            "feedback": feedback,
            "actor": str(actor),
        },
    }


class Runtime:
    def __init__(self, rid, scope: Scope, model=None):
        self.rid = rid
        self.scope = scope
        self._llm = model
        self.memory_hits = 0

    @property
    def llm(self):
        if self._llm is None:
            self._llm = factory.create()
        return self._llm

    async def save(self, s):
        draft = deepcopy(s["draft"])
        cid = self.scope.child
        actor = self.scope.actor
        async with SessionLocal.begin() as db:
            run = await AgentRepository(db).run(self.rid, True)
            await self.scope.authorize(db, True)
            previous = (run.output or {}).get("draft_version", 0)
            if previous == s["version"]:
                return {"draft": run.output["plan"]}
            if run.status != Status.RUNNING or previous + 1 != s["version"]:
                raise ConflictError()
            plan = LearningPlan(
                child_id=cid,
                goal_id=UUID(run.input["goal_id"]),
                title=draft["objective"],
                status=ReviewStatus.PENDING_APPROVAL,
                agent_run_id=self.rid,
                created_by_user_id=actor,
            )
            db.add(plan)
            await db.flush()
            for item in draft["stories"]:
                story = SocialStory(
                    child_id=cid,
                    title=item["title"],
                    agent_run_id=self.rid,
                    created_by_user_id=actor,
                )
                db.add(story)
                await db.flush()
                item["id"] = str(story.id)
                for page in item["pages"]:
                    db.add(
                        SocialStoryPage(
                            story_id=story.id,
                            page_number=page["page_number"],
                            text=page["text"],
                            pictogram_id=UUID(page["pictogram_id"])
                            if page["pictogram_id"]
                            else None,
                        )
                    )
            for item in draft["exercises"]:
                ex = Exercise(
                    child_id=cid,
                    learning_plan_id=plan.id,
                    title=item["instruction"][:200],
                    exercise_type=ExerciseType.MATCHING,
                    config=item.copy(),
                )
                db.add(ex)
                await db.flush()
                item["id"] = str(ex.id)
            plan.plan = draft
            approval = Approval(
                child_id=cid,
                agent_run_id=self.rid,
                subject_type=ApprovalSubjectType.LEARNING_PLAN,
                subject_id=plan.id,
            )
            db.add(approval)
            await db.flush()
            run.output = {
                "memory_cache_hits": self.memory_hits,
                "plan": draft,
                "draft_version": s["version"],
                "draft_id": str(plan.id),
                "approval_id": str(approval.id),
            }
            return {"draft": draft}

    async def complete_media(self, s):
        """Resume only unresolved images, retaining the original review and board slots."""
        version = s["version"]
        async with SessionLocal.begin() as db:
            run = await AgentRepository(db).run(self.rid, True)
            await self.scope.authorize(db, True)
            if run.output["draft_version"] == version + 1:
                return {"draft": run.output["plan"], "version": version + 1}
            plan, _ = await review_rows(db, run, version)
            draft = deepcopy(plan.plan)
        made = await pictures.fill(
            self.llm, self.rid, s, draft["media_requirements"], scope=self.scope
        )

        def patch(item):
            if pic := made.get(item["label"]):
                item.update(
                    pictogram_id=pic["id"],
                    glyph=pic["glyph"],
                    image_path=pic["image_path"],
                    source=pic["source"],
                )

        for w in draft["reused_vocabulary"] + draft["proposed_vocabulary"]:
            patch(w)
        draft["media_requirements"] = [w for w in draft["media_requirements"] if w not in made]
        async with SessionLocal.begin() as db:
            run = await AgentRepository(db).run(self.rid, True)
            await self.scope.authorize(db, True)
            plan, approval = await review_rows(db, run, version)
            if (
                run.status != Status.RUNNING
                or approval.status != ApprovalStatus.PENDING
                or plan.plan != s["draft"]
            ):
                raise ConflictError("Draft changed")
            for story in draft["stories"]:
                for page in story["pages"]:
                    patch(page)
                    if page["label"] in made:
                        await db.execute(
                            update(SocialStoryPage)
                            .where(
                                SocialStoryPage.story_id == UUID(story["id"]),
                                SocialStoryPage.page_number == page["page_number"],
                            )
                            .values(pictogram_id=UUID(page["pictogram_id"]))
                        )
            for exercise in draft["exercises"]:
                for choice in exercise["choices"]:
                    patch(choice)
                await db.execute(
                    update(Exercise)
                    .where(
                        Exercise.id == UUID(exercise["id"]), Exercise.learning_plan_id == plan.id
                    )
                    .values(config=exercise)
                )
            plan.plan = draft
            run.output = {**run.output, "draft_version": version + 1, "plan": draft}
        return {"draft": draft, "version": version + 1}

    async def approved(self, db, s):
        run = await AgentRepository(db).run(self.rid, True)
        await self.scope.authorize(db, True)
        plan, approval = await review_rows(db, run, s["version"])
        if (
            run.status != Status.PUBLISHING
            or approval.status != ApprovalStatus.APPROVED
            or approval.decided_by_user_id != self.scope.actor
            or plan.plan != s["draft"]
        ):
            raise ConflictError("Invalid approval")
        require_media(plan.plan)
        return run, plan

    async def check_approval(self, s):
        async with SessionLocal.begin() as db:
            await self.approved(db, s)

    async def publish(self, s):
        async with SessionLocal.begin() as db:
            run, plan = await self.approved(db, s)
            draft = deepcopy(plan.plan)
            repo = AgentRepository(db)
            for item, text in utterances(draft):
                key = s["audio"][text]
                if (
                    key != speech_service.cache_key(text)
                    or not speech_service.path_for(key).is_file()
                    or not speech_service.path_for(key).stat().st_size
                ):
                    raise ConflictError("Missing audio")
                item["audio_id"] = str(await repo.grant(self.scope.child, key))
            for w in draft["reused_vocabulary"] + draft["proposed_vocabulary"]:
                pic = w["pictogram_id"] and await db.get(
                    Pictogram, UUID(w["pictogram_id"]), with_for_update=True
                )
                if not pictogram_service.usable(pic, run.child_id, run.id):
                    raise ConflictError("Symbol unavailable")
                if pic.source == pictures.DRAFT:
                    pic.review_status = "approved"
                    # The caregiver approved this plan: its generated symbols become verified
                    # and are reused by later workflows.
                    pic.source = "kelma-verified"
                    for item in (
                        w,
                        *(page for story in draft["stories"] for page in story["pages"]),
                        *(c for ex in draft["exercises"] for c in ex["choices"]),
                    ):
                        if item["pictogram_id"] == str(pic.id):
                            item["source"] = pic.source
                    pic.license = pic.license.replace(
                        "pending caregiver review", "approved by caregiver"
                    )
            await self.place(db, draft)
            for item in draft["stories"]:
                story = await db.get(SocialStory, UUID(item["id"]), with_for_update=True)
                if (
                    not story
                    or story.deleted_at
                    or story.child_id != run.child_id
                    or story.agent_run_id != run.id
                    or story.status != ReviewStatus.DRAFT
                ):
                    raise ConflictError()
                story.status = ReviewStatus.APPROVED
                for page in item["pages"]:
                    page["vocabulary_id"] = self.word_id(draft, page["word"])
            for item in draft["exercises"]:
                ex = await db.get(Exercise, UUID(item["id"]), with_for_update=True)
                if (
                    not ex
                    or ex.deleted_at
                    or ex.child_id != run.child_id
                    or ex.learning_plan_id != plan.id
                    or ex.status != ExerciseStatus.DRAFT
                ):
                    raise ConflictError()
                for choice in item["choices"]:
                    choice["vocabulary_id"] = self.word_id(draft, choice["label"])
                ex.status = ExerciseStatus.ACTIVE
                ex.config = item
            goal = await db.get(CommunicationGoal, plan.goal_id, with_for_update=True)
            if not goal or goal.deleted_at or goal.child_id != run.child_id:
                raise ConflictError()
            goal.status = GoalStatus.ACTIVE
            plan.status = ReviewStatus.APPROVED
            plan.plan = draft
            run.output = {**run.output, "plan": draft}
            run.status = Status.COMPLETED
            run.finished_at = datetime.now(UTC)
        return {"status": "completed"}

    @staticmethod
    def word_id(draft, label):
        return next(
            w["id"]
            for w in draft["reused_vocabulary"] + draft["proposed_vocabulary"]
            if w["label"] == label
        )

    async def place(self, db, draft):
        cid = self.scope.child
        known = await AgentRepository(db).vocabulary(cid, True)
        boards = {}
        refreshed = set()
        for w in draft["reused_vocabulary"] + draft["proposed_vocabulary"]:
            pic = await db.get(Pictogram, UUID(w["pictogram_id"]), with_for_update=True)
            if (
                not pictogram_service.usable(pic, cid)
                or not ready(PictogramRead.model_validate(pic).model_dump())
                or pic.image_path != w["image_path"]
                or pic.glyph != w["glyph"]
            ):
                raise ConflictError("Symbol unavailable")
            if "id" in w:
                if w["label"] not in known or str(known[w["label"]].id) != w["id"]:
                    raise ConflictError("Vocabulary changed")
                current = known[w["label"]]
                if current.pictogram_id != pic.id:
                    previous = current.id
                    if current.child_id is None:
                        current = Vocabulary(
                            child_id=cid,
                            text=current.text,
                            gloss_en=current.gloss_en,
                            gloss_ar=current.gloss_ar,
                            gloss_fr=current.gloss_fr,
                            category=current.category,
                            transliteration=current.transliteration,
                            pictogram_id=pic.id,
                        )
                        db.add(current)
                        await db.flush()
                        w["id"] = str(current.id)
                    else:
                        current.pictogram_id = pic.id
                    affected = select(CommunicationBoard.id).where(
                        CommunicationBoard.child_id == cid
                    )
                    changed = await db.scalars(
                        update(BoardTile)
                        .where(
                            BoardTile.board_id.in_(affected),
                            BoardTile.vocabulary_id == previous,
                            BoardTile.deleted_at.is_(None),
                        )
                        .values(vocabulary_id=current.id)
                        .returning(BoardTile.board_id)
                    )
                    refreshed.update(changed)
                continue
            if w["label"] in known:
                raise ConflictError("Vocabulary already exists")
            bid = w["board_id"]
            if bid not in boards:
                if w["new_board"]:
                    board = await board_service.create_board(db, cid, name=draft["objective"][:120])
                else:
                    board = await db.get(CommunicationBoard, UUID(bid), with_for_update=True)
                    if (
                        not board
                        or board.deleted_at
                        or board.child_id != cid
                        or board.version != draft["board_version"]
                    ):
                        raise ConflictError("Board changed")
                boards[bid] = board
            board = boards[bid]
            if not 0 <= w["position"] < board.capacity or w["position"] in await TileRepository(
                db
            ).occupied_positions(board.id):
                raise ConflictError("Position unavailable")
            word = Vocabulary(
                child_id=cid,
                text=w["label"],
                gloss_en=w["english"],
                gloss_ar=w["arabic"],
                gloss_fr=w["french"],
                category=w["category"],
                pictogram_id=pic.id,
            )
            db.add(word)
            await db.flush()
            db.add(BoardTile(board_id=board.id, vocabulary_id=word.id, position=w["position"]))
            board.version += 1
            w.update(id=str(word.id), board_id=str(board.id))
        if refreshed:
            await db.execute(
                update(CommunicationBoard)
                .where(CommunicationBoard.id.in_(refreshed))
                .values(version=CommunicationBoard.version + 1)
            )
