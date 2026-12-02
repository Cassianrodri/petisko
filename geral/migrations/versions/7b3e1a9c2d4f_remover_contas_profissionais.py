"""remove contas profissionais e campos associados do histórico

Revision ID: 7b3e1a9c2d4f
Revises: c4217f9a2d31
Create Date: 2026-12-02

"""
from alembic import op
import sqlalchemy as sa


revision = "7b3e1a9c2d4f"
down_revision = "4a9f6b2e31c8"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    tables = set(inspector.get_table_names())

    if "consultas_responsaveis" in tables:
        columns = {
            column["name"]
            for column in inspector.get_columns("consultas_responsaveis")
        }
        for column_name, column_type in (
            ("diagnostico", sa.Text()),
            ("tratamento", sa.Text()),
            ("retorno", sa.Date()),
        ):
            if column_name not in columns:
                op.add_column(
                    "consultas_responsaveis",
                    sa.Column(column_name, column_type, nullable=True),
                )

    if "consultas_responsaveis" in tables:
        history_columns = {
            column["name"]
            for column in sa.inspect(connection).get_columns(
                "consultas_responsaveis"
            )
        }
        if "veterinario" in history_columns:
            with op.batch_alter_table("consultas_responsaveis") as batch_op:
                batch_op.drop_column("veterinario")

    if "consultas" in tables and "consultas_responsaveis" in tables:
        connection.execute(sa.text(
            """
            INSERT INTO consultas_responsaveis (
                pet_id, data_consulta, motivo, diagnostico, tratamento,
                observacoes, retorno, criado_em
            )
            SELECT pet_id, data_consulta, motivo, diagnostico, tratamento,
                   observacoes, retorno, criado_em
            FROM consultas
            """
        ))
        op.drop_table("consultas")

    if "vacinas" in tables:
        vaccine_columns = {
            column["name"] for column in sa.inspect(connection).get_columns(
                "vacinas"
            )
        }
        if "veterinario" in vaccine_columns:
            with op.batch_alter_table("vacinas") as batch_op:
                batch_op.drop_column("veterinario")

    if "acessos_pets" in tables:
        access_columns = {
            column["name"]
            for column in sa.inspect(connection).get_columns("acessos_pets")
        }
        if "veterinario_id" in access_columns:
            naming_convention = {
                "fk": (
                    "fk_%(table_name)s_%(column_0_name)s_"
                    "%(referred_table_name)s"
                )
            }
            access_foreign_keys = sa.inspect(connection).get_foreign_keys(
                "acessos_pets"
            )
            with op.batch_alter_table(
                "acessos_pets",
                naming_convention=naming_convention,
            ) as batch_op:
                for foreign_key in access_foreign_keys:
                    if foreign_key["constrained_columns"] == ["veterinario_id"]:
                        name = foreign_key["name"] or (
                            "fk_acessos_pets_veterinario_id_veterinarios"
                        )
                        batch_op.drop_constraint(name, type_="foreignkey")
                batch_op.drop_column("veterinario_id")

    if "veterinarios" in tables:
        op.drop_table("veterinarios")

    if "usuarios" in tables:
        connection.execute(
            sa.text(
                "UPDATE usuarios SET tipo = 'tutor' WHERE tipo = 'veterinario'"
            )
        )


def downgrade():
    raise RuntimeError(
        "Esta migração removeu dados de cadastro profissional e não pode ser "
        "revertida com segurança."
    )
