"""Database connectivity, migrations and model relationships."""

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import selectinload

from app.db.base import Base
from app.models import (
    AgentRun,
    Approval,
    ApprovalSubjectType,
    BoardTile,
    ChildAccess,
    ChildAccessRole,
    ChildProfile,
    CommunicationBoard,
    CommunicationEvent,
    CommunicationGoal,
    Exercise,
    ExerciseSession,
    ExerciseType,
    LearningPlan,
    SocialStory,
    SocialStoryPage,
    Vocabulary,
)
from tests.conftest import BACKEND_DIR, CAREGIVER, run_alembic


async def test_connects_to_separate_test_database_in_utc(db):
    assert await db.scalar(text("SELECT 1")) == 1
    assert (await db.scalar(text("SELECT current_database()"))).endswith("_test")
    assert await db.scalar(text("SHOW timezone")) == "UTC"


async def test_database_is_at_migration_head(db):
    head = ScriptDirectory.from_config(Config(str(BACKEND_DIR / "alembic.ini"))).get_current_head()
    assert await db.scalar(text("SELECT version_num FROM alembic_version")) == head


async def test_models_and_migrations_agree(db):
    """Fails if a model changed without a new migration."""
    conn = await db.connection()
    diff = await conn.run_sync(
        lambda c: compare_metadata(
            MigrationContext.configure(c, opts={"compare_type": True}), Base.metadata
        )
    )
    assert diff == []


async def test_migrations_downgrade_and_upgrade_cleanly(db):
    await db.close()
    run_alembic("downgrade", "base")
    run_alembic("upgrade", "head")


async def test_model_relationships_jsonb_and_utc_timestamps(db, seeded):
    child_id = seeded["child_id"]
    child = await db.scalar(
        select(ChildProfile)
        .where(ChildProfile.id == child_id)
        .options(
            selectinload(ChildProfile.accesses).selectinload(ChildAccess.user),
            selectinload(ChildProfile.boards)
            .selectinload(CommunicationBoard.tiles)
            .selectinload(BoardTile.vocabulary)
            .selectinload(Vocabulary.pictogram),
        )
    )
    assert child.created_at.utcoffset().total_seconds() == 0
    [access] = child.accesses
    assert access.role is ChildAccessRole.OWNER and access.user.clerk_user_id == CAREGIVER
    [board] = child.boards
    assert [t.position for t in board.tiles] == list(range(24))
    assert all(t.vocabulary.pictogram is not None for t in board.tiles)

    goal = CommunicationGoal(child_id=child_id, title="Request water with 2 words")
    run = AgentRun(child_id=child_id, agent_name="plan_drafter", output={"steps": ["model"]})
    db.add_all([goal, run])
    await db.flush()
    plan = LearningPlan(child_id=child_id, goal_id=goal.id, agent_run_id=run.id, title="Week 1",
                        plan={"sessions": [{"day": 1, "target": "ماء"}]})
    story = SocialStory(child_id=child_id, title="Going to the park", agent_run_id=run.id)
    exercise = Exercise(child_id=child_id, title="Find water", exercise_type=ExerciseType.PICTURE_CHOICE,
                        config={"target": "ماء", "distractors": ["خبز", "نلعب"]})
    db.add_all([plan, story, exercise])
    await db.flush()
    db.add_all([
        SocialStoryPage(story_id=story.id, page_number=2, text="نلعب برّا"),
        SocialStoryPage(story_id=story.id, page_number=1, text="نمشي للجنينة"),
        ExerciseSession(exercise_id=exercise.id, child_id=child_id, score=0.5, result={"correct": 1}),
        Approval(agent_run_id=run.id, child_id=child_id,
                 subject_type=ApprovalSubjectType.SOCIAL_STORY, subject_id=story.id),
    ])
    await db.commit()
    db.expunge_all()

    story = await db.scalar(select(SocialStory).options(selectinload(SocialStory.pages)))
    assert [p.page_number for p in story.pages] == [1, 2]
    run = await db.scalar(select(AgentRun).options(selectinload(AgentRun.approvals)))
    assert run.approvals[0].subject_id == story.id
    exercise = await db.scalar(select(Exercise).options(selectinload(Exercise.sessions)))
    assert exercise.config["distractors"] == ["خبز", "نلعب"] and len(exercise.sessions) == 1

    # Hard-deleting a child cascades to everything it owns; shared vocabulary survives.
    await db.execute(delete(ChildProfile).where(ChildProfile.id == child_id))
    await db.commit()
    for model in (CommunicationBoard, BoardTile, CommunicationEvent, SocialStory, SocialStoryPage,
                  Exercise, ExerciseSession, Approval, ChildAccess):
        assert await db.scalar(select(func.count()).select_from(model)) == 0, model.__name__
    assert await db.scalar(select(func.count()).select_from(Vocabulary)) == 24
