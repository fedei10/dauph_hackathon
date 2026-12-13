"""Allow caregiver reviews of speech practice attempts in the communication event log."""

from sqlalchemy.sql.elements import conv

from alembic import op

revision = "0006"
down_revision = "0005"

NAME = conv("ck_communication_events_communication_event_type")
OLD = (
    "'tile_tap', 'sentence_spoken', 'sentence_cleared', 'board_opened', 'board_closed', "
    "'speech_attempt'"
)


def upgrade():
    op.drop_constraint(NAME, "communication_events", type_="check")
    op.create_check_constraint(
        NAME, "communication_events", f"event_type IN ({OLD}, 'speech_review')"
    )


def downgrade():
    op.execute("DELETE FROM communication_events WHERE event_type = 'speech_review'")
    op.drop_constraint(NAME, "communication_events", type_="check")
    op.create_check_constraint(NAME, "communication_events", f"event_type IN ({OLD})")
