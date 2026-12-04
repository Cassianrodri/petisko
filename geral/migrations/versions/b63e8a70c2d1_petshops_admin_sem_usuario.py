"""permite pet shops cadastrados pela administração

Revision ID: b63e8a70c2d1
Revises: e18c43a90d72
Create Date: 2026-12-04

"""
from alembic import op
import sqlalchemy as sa


revision = "b63e8a70c2d1"
down_revision = "e18c43a90d72"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("petshops") as batch_op:
        batch_op.alter_column(
            "usuario_id",
            existing_type=sa.Integer(),
            nullable=True,
        )


def downgrade():
    connection = op.get_bind()
    petshop_sem_usuario = connection.execute(
        sa.text(
            "SELECT 1 FROM petshops WHERE usuario_id IS NULL LIMIT 1"
        )
    ).first()
    if petshop_sem_usuario:
        raise RuntimeError(
            "Não é possível reverter: existem pet shops cadastrados "
            "sem usuário responsável."
        )

    with op.batch_alter_table("petshops") as batch_op:
        batch_op.alter_column(
            "usuario_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
