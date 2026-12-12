"""Preserve existing IDs, paths, plan references and board slots."""

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    op.add_column("vocabulary", sa.Column("gloss_fr", sa.String(500)))
    op.add_column("vocabulary", sa.Column("gloss_ar", sa.String(500)))
    op.add_column("pictograms", sa.Column("object_key", sa.String(255)))
    op.add_column(
        "pictograms",
        sa.Column("child_id", sa.Uuid(), sa.ForeignKey("child_profiles.id", ondelete="CASCADE")),
    )
    op.create_index("ix_pictograms_child_id", "pictograms", ["child_id"])
    op.add_column(
        "pictograms",
        sa.Column("review_status", sa.String(16), nullable=False, server_default="catalog"),
    )
    op.create_check_constraint(
        "pictogram_review",
        "pictograms",
        "review_status IN ('catalog','pending','approved','rejected')",
    )
    # Unknown ownership, archived drafts and old rejected runs fail closed.
    op.execute("""UPDATE pictograms SET review_status='rejected'
                  WHERE manifest->>'generated'='true' OR source='kelma-generated'""")
    op.execute("""UPDATE pictograms p SET child_id=r.child_id, review_status=CASE
        WHEN r.status='completed' AND p.source='kelma-verified' THEN 'approved'
        WHEN r.status='awaiting_approval' AND p.source='kelma-generated' THEN 'pending'
        ELSE 'rejected' END
        FROM agent_runs r WHERE r.id::text=p.manifest->>'run_id'
        AND p.review_status='rejected' AND EXISTS (
          SELECT 1 FROM jsonb_array_elements(
              coalesce(r.output->'plan'->'proposed_vocabulary','[]') ||
              coalesce(r.output->'plan'->'reused_vocabulary','[]')
          ) w WHERE w->>'pictogram_id'=p.id::text)""")
    op.execute("""UPDATE vocabulary v SET gloss_ar=w->>'arabic', gloss_fr=w->>'french'
        FROM agent_runs r CROSS JOIN LATERAL jsonb_array_elements(
            r.output->'plan'->'proposed_vocabulary') w
        WHERE r.status='completed' AND v.child_id=r.child_id AND v.id::text=w->>'id'""")


def downgrade():
    op.drop_constraint("pictogram_review", "pictograms", type_="check")
    for name in ("review_status", "child_id", "object_key"):
        op.drop_column("pictograms", name)
    for name in ("gloss_ar", "gloss_fr"):
        op.drop_column("vocabulary", name)
