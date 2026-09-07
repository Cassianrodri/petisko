from app.extt import db
from datetime import datetime


class Usuario(db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)

    nome = db.Column(db.String(120), nullable=False)

    email = db.Column(db.String(120), unique=True, nullable=False)

    senha = db.Column(db.String(255), nullable=False)

    telefone = db.Column(db.String(20), nullable=True)

    cpf = db.Column(db.String(14), unique=True, nullable=True)

    tipo = db.Column(
        db.Enum("tutor", "veterinario", "petshop", "administrador"),
        nullable=False,
        default="tutor"
    )

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )