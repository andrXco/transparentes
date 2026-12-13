"""Store merchant credential digests and enforce one confirmation per support."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "merchant_access",
        sa.Column("merchant_id", sa.String(36), sa.ForeignKey("merchant.id"), primary_key=True),
        sa.Column("token_digest", sa.String(64), nullable=False, unique=True),
    )
    op.create_index(
        "uq_support_merchant_confirmation",
        "support_event",
        ["support_id"],
        unique=True,
        sqlite_where=sa.text("type = 'merchant_confirmed'"),
    )


def downgrade() -> None:
    op.drop_index("uq_support_merchant_confirmation", table_name="support_event")
    op.drop_table("merchant_access")
