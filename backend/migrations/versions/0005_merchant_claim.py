"""Persist assisted claim challenges and SQLite rate limits."""

from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "merchant_claim",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("support.case_id"), nullable=False),
        sa.Column("merchant_id", sa.String(36), sa.ForeignKey("merchant.id"), nullable=False),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("code_digest", sa.String(64), nullable=False),
        sa.Column("issued_at", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.Integer(), nullable=False),
        sa.Column("invalidated_at", sa.Integer()),
    )
    op.create_index("ix_merchant_claim_case", "merchant_claim", ["case_id", "invalidated_at"])
    op.create_table(
        "merchant_claim_limit",
        sa.Column("scope", sa.String(80), primary_key=True),
        sa.Column("failures", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("merchant_claim_limit")
    op.drop_table("merchant_claim")
