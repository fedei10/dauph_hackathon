"""Allow speech practice attempts in the communication event log."""

from sqlalchemy.sql.elements import conv

from alembic import op

revision = "0005"
down_revision = "0004"

# conv(): the name is already final, so the metadata naming convention must not prefix it again.
NAME = conv("ck_communication_events_communication_event_type")
OLD = "'tile_tap', 'sentence_spoken', 'sentence_cleared', 'board_opened', 'board_closed'"


def upgrade():
    op.drop_constraint(NAME, "communication_events", type_="check")
    op.create_check_constraint(
        NAME, "communication_events", f"event_type IN ({OLD}, 'speech_attempt')"
    )


def downgrade():
    op.execute("DELETE FROM communication_events WHERE event_type = 'speech_attempt'")
    op.drop_constraint(NAME, "communication_events", type_="check")
    op.create_check_constraint(NAME, "communication_events", f"event_type IN ({OLD})")
