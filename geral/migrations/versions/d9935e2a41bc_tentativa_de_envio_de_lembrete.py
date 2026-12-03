"""registra tentativas de envio de lembretes

Revision ID: d9935e2a41bc
Revises: c672a3f19b20
Create Date: 2026-12-03 14:15:00

"""
from alembic import op
import sqlalchemy as sa


revision = "d9935e2a41bc"
down_revision = "c672a3f19b20"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "notificacoes",
        sa.Column("email_lembrete_tentado_em", sa.DateTime(), nullable=True),
    )


def downgrade():
    op.drop_column("notificacoes", "email_lembrete_tentado_em")
