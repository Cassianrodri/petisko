"""adiciona dados de agendamento e envio às notificações

Revision ID: c672a3f19b20
Revises: 7b3e1a9c2d4f
Create Date: 2026-12-03 14:00:00

"""
from alembic import op
import sqlalchemy as sa


revision = "c672a3f19b20"
down_revision = "7b3e1a9c2d4f"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "notificacoes",
        sa.Column("evento_em", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "notificacoes",
        sa.Column("origem", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "notificacoes",
        sa.Column(
            "email_confirmacao_enviado_em",
            sa.DateTime(),
            nullable=True,
        ),
    )
    op.add_column(
        "notificacoes",
        sa.Column(
            "email_confirmacao_tentado_em",
            sa.DateTime(),
            nullable=True,
        ),
    )
    op.add_column(
        "notificacoes",
        sa.Column(
            "email_lembrete_enviado_em",
            sa.DateTime(),
            nullable=True,
        ),
    )
    op.create_index(
        "uq_notificacoes_origem",
        "notificacoes",
        ["origem"],
        unique=True,
    )


def downgrade():
    op.drop_index("uq_notificacoes_origem", table_name="notificacoes")
    op.drop_column("notificacoes", "email_lembrete_enviado_em")
    op.drop_column("notificacoes", "email_confirmacao_tentado_em")
    op.drop_column("notificacoes", "email_confirmacao_enviado_em")
    op.drop_column("notificacoes", "origem")
    op.drop_column("notificacoes", "evento_em")
