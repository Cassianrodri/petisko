"""allow users to register multiple pet shops

Revision ID: 4a9f6b2e31c8
Revises: c4217f9a2d31
Create Date: 2026-12-01 19:48:00

"""
import sqlalchemy as sa
from alembic import op


revision = "4a9f6b2e31c8"
down_revision = "c4217f9a2d31"
branch_labels = None
depends_on = None


_UNIQUE_CONVENTION = {
    "uq": "uq_%(table_name)s_%(column_0_name)s"
}
_UNIQUE_NAME = "uq_petshops_usuario_id"


def upgrade():
    bind = op.get_bind()
    unique_constraint = next(
        (
            constraint
            for constraint in sa.inspect(bind).get_unique_constraints("petshops")
            if constraint["column_names"] == ["usuario_id"]
        ),
        None,
    )
    if unique_constraint:
        constraint_name = unique_constraint["name"] or _UNIQUE_NAME
        with op.batch_alter_table(
            "petshops",
            naming_convention=_UNIQUE_CONVENTION,
        ) as batch_op:
            batch_op.drop_constraint(constraint_name, type_="unique")

    indexes = {
        index["name"]
        for index in sa.inspect(bind).get_indexes("petshops")
    }
    if "ix_petshops_usuario_id" not in indexes:
        op.create_index(
            "ix_petshops_usuario_id",
            "petshops",
            ["usuario_id"],
            unique=False,
        )


def downgrade():
    op.drop_index("ix_petshops_usuario_id", table_name="petshops")
    with op.batch_alter_table(
        "petshops",
        naming_convention=_UNIQUE_CONVENTION,
    ) as batch_op:
        batch_op.create_unique_constraint(
            _UNIQUE_NAME,
            ["usuario_id"],
        )
