"""Persist the last successful public projection in the operational database."""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "duplicate_alerts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "public_summary_metadata",
        sa.Column("singleton", sa.Boolean(), primary_key=True),
        sa.Column("cutoff_at", sa.String(32), nullable=False),
        sa.Column("simulated", sa.Boolean(), nullable=False),
        sa.Column("source", sa.String(160), nullable=False),
        sa.CheckConstraint("singleton = 1", name="ck_public_summary_singleton"),
    )
    op.create_table(
        "public_summary_cell",
        sa.Column("municipality", sa.String(5), sa.ForeignKey("municipality.divipola"), primary_key=True),
        sa.Column("period", sa.String(7), primary_key=True),
        sa.Column("support_type", sa.String(40), primary_key=True),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("merchant_count", sa.Integer(), nullable=False),
        sa.CheckConstraint("merchant_count BETWEEN 1 AND count", name="ck_summary_merchant_count"),
        sa.Column("amount_cop", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("count >= 0", name="ck_summary_count_nonnegative"),
        sa.CheckConstraint("amount_cop BETWEEN 0 AND 9007199254740991", name="ck_summary_amount_range"),
    )


def downgrade() -> None:
    op.drop_table("public_summary_cell")
    op.drop_table("public_summary_metadata")
