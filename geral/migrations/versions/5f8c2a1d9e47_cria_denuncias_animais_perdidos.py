"""cria tabela de denúncias de anúncios de animais perdidos

Revision ID: 5f8c2a1d9e47
Revises: b63e8a70c2d1
Create Date: 2026-12-06

"""
from alembic import op
import sqlalchemy as sa


revision = "5f8c2a1d9e47"
down_revision = "b63e8a70c2d1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "denuncias_animais_perdidos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("animal_perdido_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("motivo", sa.Text(), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["animal_perdido_id"],
            ["animais_perdidos.id"],
        ),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "animal_perdido_id",
            "usuario_id",
            name="uq_denuncia_animal_usuario",
        ),
    )


def downgrade():
    op.drop_table("denuncias_animais_perdidos")
