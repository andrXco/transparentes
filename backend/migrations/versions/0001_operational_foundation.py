"""Create the operational reference tables and pseudonymous merchant identity."""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    municipality = op.create_table(
        "municipality",
        sa.Column("divipola", sa.String(5), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
    )
    op.bulk_insert(municipality, [{"divipola": "66001", "name": "Pereira"}])
    op.create_table(
        "organization",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("type", sa.String(40), nullable=False),
    )
    op.create_table(
        "program",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
    )
    op.create_table(
        "merchant",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("identity_digest", sa.String(64), nullable=False),
        sa.Column("key_version", sa.Integer(), nullable=False),
        sa.UniqueConstraint("key_version", "identity_digest", name="uq_merchant_identity"),
    )


def downgrade() -> None:
    op.drop_table("merchant")
    op.drop_table("program")
    op.drop_table("organization")
    op.drop_table("municipality")
