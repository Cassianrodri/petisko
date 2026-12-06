from datetime import datetime

from sqlalchemy import UniqueConstraint

from app.extt import db


class DenunciaAnimalPerdido(db.Model):
    __tablename__ = "denuncias_animais_perdidos"
    __table_args__ = (
        UniqueConstraint(
            "animal_perdido_id",
            "usuario_id",
            name="uq_denuncia_animal_usuario",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    animal_perdido_id = db.Column(
        db.Integer,
        db.ForeignKey("animais_perdidos.id"),
        nullable=False,
    )
    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False,
    )
    motivo = db.Column(db.Text, nullable=False)
    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False,
    )
