"""permite publicar animais encontrados sem cadastrar pet

Revision ID: 71c4a0e9d2f6
Revises: 5f8c2a1d9e47
Create Date: 2026-12-06

"""
from alembic import op
import sqlalchemy as sa


revision = "71c4a0e9d2f6"
down_revision = "5f8c2a1d9e47"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("animais_perdidos") as batch_op:
        batch_op.alter_column(
            "pet_id",
            existing_type=sa.Integer(),
            nullable=True,
        )
        batch_op.add_column(sa.Column("animal_nome", sa.String(100)))
        batch_op.add_column(sa.Column("animal_especie", sa.String(50)))
        batch_op.add_column(sa.Column("animal_raca", sa.String(100)))
        batch_op.add_column(sa.Column("animal_sexo", sa.String(20)))
        batch_op.add_column(sa.Column("animal_cor", sa.String(100)))


def downgrade():
    connection = op.get_bind()
    anuncio_sem_pet = connection.execute(
        sa.text(
            "SELECT 1 FROM animais_perdidos "
            "WHERE pet_id IS NULL LIMIT 1"
        )
    ).first()
    if anuncio_sem_pet:
        raise RuntimeError(
            "Não é possível reverter: existem anúncios sem pet associado."
        )

    with op.batch_alter_table("animais_perdidos") as batch_op:
        batch_op.drop_column("animal_cor")
        batch_op.drop_column("animal_sexo")
        batch_op.drop_column("animal_raca")
        batch_op.drop_column("animal_especie")
        batch_op.drop_column("animal_nome")
        batch_op.alter_column(
            "pet_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
