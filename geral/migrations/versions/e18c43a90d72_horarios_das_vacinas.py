"""adiciona horários às aplicações de vacina

Revision ID: e18c43a90d72
Revises: d9935e2a41bc
Create Date: 2026-12-03 14:45:00

"""
from alembic import op
import sqlalchemy as sa


revision = "e18c43a90d72"
down_revision = "d9935e2a41bc"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "vacinas",
        sa.Column("hora_aplicacao", sa.Time(), nullable=True),
    )
    op.add_column(
        "vacinas",
        sa.Column("hora_proxima_dose", sa.Time(), nullable=True),
    )


def downgrade():
    op.drop_column("vacinas", "hora_proxima_dose")
    op.drop_column("vacinas", "hora_aplicacao")
