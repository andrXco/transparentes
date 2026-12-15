"""Record auditable assignments of supports to officials of the same entity (#89).

Each row is a new assignment (or an unassignment, with assigned_to NULL); the current
assignment is the latest row. Rows are never updated or deleted, and canonical_event_v1
and the event hash chain do not change.
"""

from alembic import op
import sqlalchemy as sa

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "support_assignment",
        sa.Column("sequence", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("support_id", sa.String(36), sa.ForeignKey("support.id"), nullable=False),
        sa.Column("assigned_to", sa.String(64)),
        sa.Column("assigned_by", sa.String(64), nullable=False),
        sa.Column("assigned_at", sa.String(32), nullable=False),
    )
    op.create_index(
        "ix_support_assignment_support", "support_assignment", ["support_id", "sequence"]
    )
    for action in ("UPDATE", "DELETE"):
        op.execute(f"""
            CREATE TRIGGER support_assignment_no_{action.lower()}
            BEFORE {action} ON support_assignment
            BEGIN SELECT RAISE(ABORT, 'support_assignment is append-only'); END
        """)


def downgrade() -> None:
    op.execute("DROP TRIGGER support_assignment_no_delete")
    op.execute("DROP TRIGGER support_assignment_no_update")
    op.drop_index("ix_support_assignment_support", table_name="support_assignment")
    op.drop_table("support_assignment")
