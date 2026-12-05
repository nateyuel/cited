"""Add what a public demo needs: document ownership, usage counters, saved answers.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("protected", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("documents", sa.Column("owner_id", sa.String(64), nullable=True))
    op.create_index("ix_documents_owner_id", "documents", ["owner_id"])
    op.create_table(
        "usage_counters",
        sa.Column("scope", sa.String(32), primary_key=True),
        sa.Column("subject", sa.String(64), primary_key=True),
        sa.Column("window_start", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("count", sa.Integer(), nullable=False),
    )
    op.create_table(
        "saved_answers",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("events", sa.Text(), nullable=False),
        sa.Column("seconds", sa.Float(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_table("saved_answers")
    op.drop_table("usage_counters")
    op.drop_index("ix_documents_owner_id", "documents")
    op.drop_column("documents", "owner_id")
    op.drop_column("documents", "protected")
