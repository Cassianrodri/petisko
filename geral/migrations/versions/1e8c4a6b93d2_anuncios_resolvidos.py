"""adiciona estado resolvido aos anúncios de animais

Revision ID: 1e8c4a6b93d2
Revises: d4a19c7e2b51
Create Date: 2026-12-06

"""
from alembic import op
import sqlalchemy as sa


revision = "1e8c4a6b93d2"
down_revision = "d4a19c7e2b51"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "animais_perdidos",
        sa.Column(
            "resolvido",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )


def downgrade():
    op.drop_column("animais_perdidos", "resolvido")
