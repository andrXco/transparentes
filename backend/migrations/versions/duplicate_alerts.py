"""Store duplicate review alerts and their resolutions."""

import sqlalchemy as sa
from alembic import op

revision = "duplicate_alerts"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "duplicate_alert",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("support_id", sa.String(36), sa.ForeignKey("support.id"), nullable=False),
        sa.Column("candidate_id", sa.String(36), sa.ForeignKey("support.id"), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("resolution", sa.Text()),
        sa.Column("resolved_by", sa.String(64)),
        sa.Column("resolved_at", sa.String(32)),
        sa.UniqueConstraint("support_id", "candidate_id", name="uq_duplicate_alert_pair"),
        sa.CheckConstraint("support_id <> candidate_id", name="ck_duplicate_alert_distinct"),
        sa.CheckConstraint(
            "(resolution IS NULL AND resolved_by IS NULL AND resolved_at IS NULL) OR "
            "(resolution IS NOT NULL AND resolved_by IS NOT NULL AND resolved_at IS NOT NULL)",
            name="ck_duplicate_alert_resolution",
        ),
    )


def downgrade() -> None:
    op.drop_table("duplicate_alert")
