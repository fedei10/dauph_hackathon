"""Review queue and approved presentation preferences."""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_table(
        "preference_memories",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "child_id",
            sa.Uuid(),
            sa.ForeignKey("child_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_run_id",
            sa.Uuid(),
            sa.ForeignKey("agent_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("topic", sa.String(32), nullable=False),
        sa.Column("aspect", sa.String(32), nullable=False),
        sa.Column("value", sa.String(48), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("reviewed_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status in ('pending','approved','rejected','revoked')", name="memory_status"
        ),
        sa.CheckConstraint(
            "topic in ('general','school','meals','play','dressing','discomfort')",
            name="memory_topic",
        ),
        sa.CheckConstraint(
            "(aspect='matching' AND value in ('two_choices','four_choices')) OR "
            "(aspect='story_length' AND value in ('short_story','longer_story')) OR "
            "(aspect='perspective' AND value in ('first_person','third_person'))",
            name="memory_presentation",
        ),
    )
    op.create_index("ix_preference_memories_child_id", "preference_memories", ["child_id"])
    op.create_index(
        "uq_active_preference",
        "preference_memories",
        ["child_id", "topic", "aspect"],
        unique=True,
        postgresql_where=sa.text("status = 'approved'"),
    )
    op.create_index(
        "uq_proposed_preference",
        "preference_memories",
        ["source_run_id", "topic", "aspect"],
        unique=True,
    )


def downgrade():
    op.drop_table("preference_memories")
