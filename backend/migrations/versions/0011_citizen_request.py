"""Store the optional, non-sensitive characterization of a merchant (#67).

Citizen requests reuse support, source_record and support_event; only the
characterization needs a table. canonical_event_v1 and the hash chain do not change.
"""

from alembic import op
import sqlalchemy as sa

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "merchant_profile",
        sa.Column("merchant_id", sa.String(36), sa.ForeignKey("merchant.id"), primary_key=True),
        sa.Column("municipality", sa.String(5)),
        sa.Column("economic_activity", sa.String(40)),
        sa.CheckConstraint(
            "municipality IS NULL OR municipality IN ('66001', '76001', '17001')",
            name="ck_merchant_profile_municipality",
        ),
        sa.CheckConstraint(
            "economic_activity IS NULL OR economic_activity IN "
            "('street_vending', 'personal_services', 'artisan_production')",
            name="ck_merchant_profile_activity",
        ),
    )


def downgrade() -> None:
    op.drop_table("merchant_profile")
