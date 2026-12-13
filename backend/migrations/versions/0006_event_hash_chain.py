"""Backfill version 1 hashes and store the last hash of each event stream."""

import sqlalchemy as sa
from alembic import op

from app.adapters.outbound.event_hasher import Sha256EventHasher
from app.application.event_hasher import canonical_event_v1

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("support_event", sa.Column("hash_version", sa.Integer()))
    op.add_column("support_event", sa.Column("previous_hash", sa.String(64)))
    op.add_column("support_event", sa.Column("event_hash", sa.String(64)))
    op.create_table(
        "support_event_head",
        sa.Column("support_id", sa.String(36), sa.ForeignKey("support.id"), primary_key=True),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_hash", sa.String(64), nullable=False),
    )
    connection = op.get_bind()
    hasher = Sha256EventHasher()
    supports = connection.execute(sa.text("SELECT id FROM support ORDER BY id"))
    for support_id in supports.scalars():
        events = connection.execute(sa.text("""
            SELECT * FROM support_event WHERE support_id = :support_id ORDER BY sequence
        """), {"support_id": support_id}).mappings().all()
        previous_hash = None
        for event in events:
            digest = hasher.digest(canonical_event_v1(event, previous_hash))
            connection.execute(sa.text("""
                UPDATE support_event SET hash_version = 1, previous_hash = :previous_hash,
                    event_hash = :event_hash WHERE id = :id
            """), {"id": event["id"], "previous_hash": previous_hash, "event_hash": digest})
            previous_hash = digest
        if events:
            connection.execute(sa.text("""
                INSERT INTO support_event_head (support_id, sequence, event_hash)
                VALUES (:support_id, :sequence, :event_hash)
            """), {"support_id": support_id, "sequence": events[-1]["sequence"], "event_hash": previous_hash})


def downgrade() -> None:
    op.drop_table("support_event_head")
    op.drop_column("support_event", "event_hash")
    op.drop_column("support_event", "previous_hash")
    op.drop_column("support_event", "hash_version")
