"""adiciona preferências, dados de conta e canais de notificação

Revision ID: 9f26c6d4b8a1
Revises: 86c1d9a24e73
Create Date: 2026-12-06

"""
from alembic import op
import sqlalchemy as sa


revision = "9f26c6d4b8a1"
down_revision = "86c1d9a24e73"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "usuarios",
        sa.Column("cidade", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "usuarios",
        sa.Column(
            "pref_email",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
    )
    op.add_column(
        "usuarios",
        sa.Column(
            "pref_push",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "usuarios",
        sa.Column(
            "pref_whatsapp",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.create_table(
        "push_subscriptions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("endpoint", sa.Text(), nullable=False),
        sa.Column("endpoint_hash", sa.String(length=64), nullable=False),
        sa.Column("p256dh", sa.String(length=256), nullable=False),
        sa.Column("auth", sa.String(length=256), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("endpoint_hash"),
    )
    op.create_index(
        "ix_push_subscriptions_usuario_id",
        "push_subscriptions",
        ["usuario_id"],
    )
    op.create_table(
        "notificacoes_entregas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("notificacao_id", sa.Integer(), nullable=False),
        sa.Column("canal", sa.String(length=20), nullable=False),
        sa.Column("evento", sa.String(length=20), nullable=False),
        sa.Column("tentado_em", sa.DateTime(), nullable=True),
        sa.Column("enviado_em", sa.DateTime(), nullable=True),
        sa.Column("erro", sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(
            ["notificacao_id"],
            ["notificacoes.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "notificacao_id",
            "canal",
            "evento",
            name="uq_notificacao_canal_evento",
        ),
    )


def downgrade():
    op.drop_table("notificacoes_entregas")
    op.drop_index(
        "ix_push_subscriptions_usuario_id",
        table_name="push_subscriptions",
    )
    op.drop_table("push_subscriptions")
    op.drop_column("usuarios", "pref_whatsapp")
    op.drop_column("usuarios", "pref_push")
    op.drop_column("usuarios", "pref_email")
    op.drop_column("usuarios", "cidade")
