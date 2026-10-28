from app.extt import db
from datetime import datetime


class Pet(db.Model):
    __tablename__ = "pets"

    id = db.Column(db.Integer, primary_key=True)

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False
    )

    nome = db.Column(db.String(100), nullable=False)

    especie = db.Column(db.String(50), nullable=False)

    raca = db.Column(db.String(100), nullable=True)

    sexo = db.Column(db.String(20), nullable=True)

    data_nascimento = db.Column(db.Date, nullable=True)

    peso = db.Column(db.Numeric(5, 2), nullable=True)

    cor = db.Column(db.String(100), nullable=True)

    microchip = db.Column(db.String(50), unique=True, nullable=True)

    foto = db.Column(db.String(255), nullable=True)

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )