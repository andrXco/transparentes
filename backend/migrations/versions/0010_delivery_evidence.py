"""Record evidence files attached to delivery events (#88).

The files live on the persistent volume, named by their SHA-256. This table only
links them to an event; canonical_event_v1 and the event hash chain do not change.
"""

from alembic import op
import sqlalchemy as sa

revision = "0010"
# Reserved chain (#88): 0008 -> 0009 (#67) -> 0010. Re-chained on the live head when #67 lands.
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "delivery_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("event_id", sa.String(36), sa.ForeignKey("support_event.id"), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("media_type", sa.String(32), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("uploaded_by", sa.String(64), nullable=False),
        sa.Column("uploaded_at", sa.String(32), nullable=False),
        sa.UniqueConstraint("event_id", "sha256", name="uq_delivery_evidence_event_file"),
        sa.CheckConstraint("length(sha256) = 64", name="ck_delivery_evidence_sha256"),
        sa.CheckConstraint("size_bytes > 0", name="ck_delivery_evidence_size"),
        sa.CheckConstraint(
            "media_type IN ('application/pdf', 'image/jpeg', 'image/png')",
            name="ck_delivery_evidence_media_type",
        ),
    )
    op.create_index("ix_delivery_evidence_event_id", "delivery_evidence", ["event_id"])


def downgrade() -> None:
    op.drop_index("ix_delivery_evidence_event_id", table_name="delivery_evidence")
    op.drop_table("delivery_evidence")
