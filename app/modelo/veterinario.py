from app.extt import db
from datetime import datetime


class Veterinario(db.Model):
    __tablename__ = "veterinarios"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False,
        unique=True
    )

    crmv = db.Column(
        db.String(30),
        unique=True,
        nullable=False
    )

    especialidade = db.Column(
        db.String(100),
        nullable=True
    )

    telefone_profissional = db.Column(
        db.String(20),
        nullable=True
    )

    endereco = db.Column(
        db.String(255),
        nullable=True
    )

    cidade = db.Column(
        db.String(100),
        nullable=True
    )

    estado = db.Column(
        db.String(2),
        nullable=True
    )

    descricao = db.Column(
        db.Text,
        nullable=True
    )

    foto = db.Column(
        db.String(255),
        nullable=True
    )

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )