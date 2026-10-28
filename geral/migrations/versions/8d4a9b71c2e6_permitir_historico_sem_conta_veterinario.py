"""permite preservar histórico após excluir conta veterinária

Revision ID: 8d4a9b71c2e6
Revises: 3d5c3da4fdbe
Create Date: 2026-10-28 18:02:00

"""
from alembic import op
import sqlalchemy as sa


revision = "8d4a9b71c2e6"
down_revision = "3d5c3da4fdbe"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("veterinarios") as batch_op:
        batch_op.alter_column(
            "usuario_id",
            existing_type=sa.Integer(),
            nullable=True,
        )


def downgrade():
    connection = op.get_bind()
    contas_anonimizadas = connection.execute(
        sa.text(
            "SELECT COUNT(*) FROM veterinarios WHERE usuario_id IS NULL"
        )
    ).scalar_one()
    if contas_anonimizadas:
        raise RuntimeError(
            "Não é possível reverter: há cadastros veterinários preservados "
            "sem conta vinculada."
        )

    with op.batch_alter_table("veterinarios") as batch_op:
        batch_op.alter_column(
            "usuario_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
