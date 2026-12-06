from app.extt import db
from datetime import datetime


PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO = "lembrete-personalizado:"


class Notificacao(db.Model):
    __tablename__ = "notificacoes"

    id = db.Column(db.Integer, primary_key=True)

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False
    )

    pet_id = db.Column(
        db.Integer,
        db.ForeignKey("pets.id"),
        nullable=True
    )

    titulo = db.Column(
        db.String(150),
        nullable=False
    )

    mensagem = db.Column(
        db.Text,
        nullable=False
    )

    tipo = db.Column(
        db.Enum(
            "vacina",
            "consulta",
            "retorno",
            "outro"
        ),
        nullable=False,
        default="outro"
    )

    data_lembrete = db.Column(
        db.DateTime,
        nullable=True
    )

    evento_em = db.Column(
        db.DateTime,
        nullable=True
    )

    origem = db.Column(
        db.String(120),
        nullable=True,
        unique=True
    )

    email_confirmacao_enviado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    email_confirmacao_tentado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    email_lembrete_enviado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    email_lembrete_tentado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    lida = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )