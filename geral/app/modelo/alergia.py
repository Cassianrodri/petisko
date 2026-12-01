from datetime import datetime

from app.extt import db


class Alergia(db.Model):
    __tablename__ = "alergias"

    id = db.Column(db.Integer, primary_key=True)
    pet_id = db.Column(
        db.Integer,
        db.ForeignKey("pets.id"),
        nullable=False,
        index=True,
    )
    nome = db.Column(db.String(150), nullable=False)
    observacoes = db.Column(db.Text, nullable=True)
    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False,
    )
