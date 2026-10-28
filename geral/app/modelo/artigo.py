from app.extt import db
from datetime import datetime


class Artigo(db.Model):
    __tablename__ = "artigos"

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    titulo = db.Column(
        db.String(200),
        nullable=False
    )

    resumo = db.Column(
        db.String(500),
        nullable=True
    )

    conteudo = db.Column(
        db.Text,
        nullable=False
    )

    imagem = db.Column(
        db.String(255),
        nullable=True
    )

    autor = db.Column(
        db.String(150),
        nullable=True
    )

    categoria = db.Column(
        db.String(100),
        nullable=True
    )

    publicado = db.Column(
        db.Boolean,
        nullable=False
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=False
    )