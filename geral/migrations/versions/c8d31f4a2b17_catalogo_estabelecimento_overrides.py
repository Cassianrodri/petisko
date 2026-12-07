"""cria sobrescritas do catálogo de estabelecimentos

Revision ID: c8d31f4a2b17
Revises: 1e8c4a6b93d2
Create Date: 2026-12-07

"""
from alembic import op
import sqlalchemy as sa


revision = "c8d31f4a2b17"
down_revision = "1e8c4a6b93d2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "catalogo_estabelecimento_overrides",
        sa.Column("catalogo_id", sa.String(length=150), primary_key=True),
        sa.Column("dados", sa.JSON(), nullable=False),
    )


def downgrade():
    op.drop_table("catalogo_estabelecimento_overrides")
