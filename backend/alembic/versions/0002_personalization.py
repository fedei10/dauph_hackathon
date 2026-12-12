"""Private audio grants, pictogram provenance and durable run identity."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0002"
down_revision = "0001"
OLD = "'queued','running','succeeded','failed','cancelled'"
NEW = OLD + ",'awaiting_approval','publishing','completed','rejected'"


def statuses(values):
    name = op.f("ck_agent_runs_agent_run_status")
    op.drop_constraint(name, "agent_runs", type_="check")
    op.create_check_constraint(name, "agent_runs", f"status IN ({values})")


def upgrade():
    statuses(NEW)
    op.add_column("agent_runs", sa.Column("thread_id", sa.String(64), unique=True))
    op.add_column("pictograms", sa.Column("manifest", JSONB()))
    op.create_table(
        "audio_assets",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "child_id",
            sa.Uuid(),
            sa.ForeignKey("child_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("cache_key", sa.String(64), nullable=False),
        sa.UniqueConstraint("child_id", "cache_key"),
    )


def downgrade():
    op.execute("UPDATE agent_runs SET status='succeeded' WHERE status='completed'")
    op.execute(f"UPDATE agent_runs SET status='cancelled' WHERE status NOT IN ({OLD})")
    statuses(OLD)
    op.drop_table("audio_assets")
    op.drop_column("agent_runs", "thread_id")
    op.drop_column("pictograms", "manifest")
