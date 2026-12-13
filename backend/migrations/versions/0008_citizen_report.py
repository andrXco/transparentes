"""Persist anonymous citizen reports and index the acceptance window."""

from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "citizen_report",
        sa.Column("receipt_id", sa.String(36), primary_key=True),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("description", sa.String(1000), nullable=False),
        sa.Column("municipality", sa.String(5)),
        sa.Column("case_reference", sa.String(64)),
        sa.Column("received_at", sa.Integer(), nullable=False),
    )
    op.create_index("ix_citizen_report_received_at", "citizen_report", ["received_at"])


def downgrade() -> None:
    op.drop_index("ix_citizen_report_received_at", table_name="citizen_report")
    op.drop_table("citizen_report")
