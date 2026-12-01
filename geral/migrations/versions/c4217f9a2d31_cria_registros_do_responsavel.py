"""cria registros de consulta e alergia informados pelo responsável

Revision ID: c4217f9a2d31
Revises: 8d4a9b71c2e6
Create Date: 2026-12-01 18:20:00

"""
from alembic import op
import sqlalchemy as sa


revision = "c4217f9a2d31"
down_revision = "8d4a9b71c2e6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "consultas_responsaveis",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pet_id", sa.Integer(), nullable=False),
        sa.Column("data_consulta", sa.DateTime(), nullable=False),
        sa.Column("veterinario", sa.String(length=150), nullable=False),
        sa.Column("motivo", sa.String(length=255), nullable=True),
        sa.Column("observacoes", sa.Text(), nullable=True),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["pet_id"], ["pets.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_consultas_responsaveis_pet_id",
        "consultas_responsaveis",
        ["pet_id"],
    )
    op.create_table(
        "alergias",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pet_id", sa.Integer(), nullable=False),
        sa.Column("nome", sa.String(length=150), nullable=False),
        sa.Column("observacoes", sa.Text(), nullable=True),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["pet_id"], ["pets.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alergias_pet_id", "alergias", ["pet_id"])


def downgrade():
    op.drop_index("ix_alergias_pet_id", table_name="alergias")
    op.drop_table("alergias")
    op.drop_index(
        "ix_consultas_responsaveis_pet_id",
        table_name="consultas_responsaveis",
    )
    op.drop_table("consultas_responsaveis")
