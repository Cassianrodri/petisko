"""classifica estabelecimentos cadastrados no mapa

Revision ID: 86c1d9a24e73
Revises: 71c4a0e9d2f6
Create Date: 2026-12-06

"""
from alembic import op
import sqlalchemy as sa


revision = "86c1d9a24e73"
down_revision = "71c4a0e9d2f6"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "petshops",
        sa.Column(
            "tipo_estabelecimento",
            sa.String(length=20),
            server_default="petshop",
            nullable=False,
        ),
    )


def downgrade():
    op.drop_column("petshops", "tipo_estabelecimento")
