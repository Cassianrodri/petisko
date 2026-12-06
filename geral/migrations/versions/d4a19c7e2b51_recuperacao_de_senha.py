"""adiciona tokens de recuperação de senha

Revision ID: d4a19c7e2b51
Revises: 9f26c6d4b8a1
Create Date: 2026-12-06

"""
from alembic import op
import sqlalchemy as sa


revision = "d4a19c7e2b51"
down_revision = "9f26c6d4b8a1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "tokens_recuperacao_senha",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("expira_em", sa.DateTime(), nullable=False),
        sa.Column("utilizado_em", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
        sa.UniqueConstraint("usuario_id"),
    )


def downgrade():
    op.drop_table("tokens_recuperacao_senha")
