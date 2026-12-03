"""websites and checks

Revision ID: 0001
Revises:
Create Date: 2026-12-03
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "websites",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("url", sa.String(2048), nullable=False, unique=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_table(
        "checks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "website_id",
            sa.Integer(),
            sa.ForeignKey("websites.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "checked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("tls_valid", sa.Boolean()),
        sa.Column("tls_days_left", sa.Integer()),
        sa.Column("tls_error", sa.Text()),
        sa.Column("status_code", sa.Integer()),
        sa.Column("hsts", sa.Text()),
        sa.Column("csp", sa.Text()),
        sa.Column("error", sa.Text()),
    )
    op.create_index("ix_checks_website_id_id", "checks", ["website_id", "id"])


def downgrade() -> None:
    op.drop_table("checks")
    op.drop_table("websites")
