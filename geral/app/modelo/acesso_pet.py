from app.extt import db
from datetime import datetime


class AcessoPet(db.Model):
    __tablename__ = "acessos_pets"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    pet_id = db.Column(
        db.Integer,
        db.ForeignKey("pets.id"),
        nullable=False
    )

    veterinario_id = db.Column(
        db.Integer,
        db.ForeignKey("veterinarios.id", ondelete="SET NULL"),
        nullable=True
    )

    codigo = db.Column(
        db.String(20),
        unique=True,
        nullable=False
    )

    status = db.Column(
        db.Enum(
            "pendente",
            "aceito",
            "recusado",
            name="acessopetstatus",
        ),
        nullable=False,
        default="pendente"
    )

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    atualizado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )