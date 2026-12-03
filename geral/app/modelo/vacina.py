from app.extt import db
from datetime import datetime


class Vacina(db.Model):
    __tablename__ = "vacinas"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    pet_id = db.Column(
        db.Integer,
        db.ForeignKey("pets.id"),
        nullable=False
    )

    nome = db.Column(
        db.String(150),
        nullable=False
    )

    fabricante = db.Column(
        db.String(150),
        nullable=True
    )

    lote = db.Column(
        db.String(100),
        nullable=True
    )

    data_aplicacao = db.Column(
        db.Date,
        nullable=False
    )

    hora_aplicacao = db.Column(
        db.Time,
        nullable=True
    )

    proxima_dose = db.Column(
        db.Date,
        nullable=True
    )

    hora_proxima_dose = db.Column(
        db.Time,
        nullable=True
    )

    observacoes = db.Column(
        db.Text,
        nullable=True
    )

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )