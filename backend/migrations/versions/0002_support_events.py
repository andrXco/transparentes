"""Create supports, provenance and append-only event storage."""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "support",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), nullable=False, unique=True),
        sa.Column("merchant_id", sa.String(36), sa.ForeignKey("merchant.id"), nullable=False),
        sa.Column("program_id", sa.String(64), sa.ForeignKey("program.id"), nullable=False),
        sa.Column("municipality", sa.String(5), sa.ForeignKey("municipality.divipola"), nullable=False),
        sa.Column("support_type", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
    )
    op.create_index("ix_support_merchant", "support", ["merchant_id"])
    op.create_table(
        "source_record",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("support_id", sa.String(36), sa.ForeignKey("support.id")),
        sa.Column("merchant_id", sa.String(36), sa.ForeignKey("merchant.id"), nullable=False),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("municipality", sa.String(5), sa.ForeignKey("municipality.divipola"), nullable=False),
        sa.Column("system", sa.String(64), nullable=False),
        sa.Column("external_id", sa.String(64), nullable=False),
        sa.Column("ingested_at", sa.String(32), nullable=False),
        sa.UniqueConstraint("organization_id", "system", "external_id", name="uq_source_origin"),
    )
    op.create_index("ix_source_support", "source_record", ["support_id"])
    op.create_table(
        "support_event",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("support_id", sa.String(36), sa.ForeignKey("support.id"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(24), nullable=False),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("municipality", sa.String(5), sa.ForeignKey("municipality.divipola"), nullable=False),
        sa.Column("source_record_id", sa.String(36), sa.ForeignKey("source_record.id")),
        sa.Column("occurred_at", sa.String(32), nullable=False),
        sa.Column("recorded_at", sa.String(32), nullable=False),
        sa.Column("amount_cop", sa.BigInteger()),
        sa.Column("corrects_event_id", sa.String(36), sa.ForeignKey("support_event.id")),
        sa.Column("reason", sa.String(300)),
        sa.Column("recovery_result", sa.String(20)),
        sa.UniqueConstraint("support_id", "sequence", name="uq_support_event_sequence"),
        sa.CheckConstraint("sequence > 0", name="ck_support_event_sequence"),
        sa.CheckConstraint(
            "amount_cop BETWEEN 0 AND 9007199254740991", name="ck_support_event_amount"
        ),
    )


def downgrade() -> None:
    op.drop_table("support_event")
    op.drop_table("source_record")
    op.drop_table("support")
