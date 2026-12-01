from datetime import datetime

from app.extt import db


class MensagemChat(db.Model):
    __tablename__ = "mensagens_chat"

    id = db.Column(db.Integer, primary_key=True)

    acesso_id = db.Column(
        db.Integer,
        db.ForeignKey("acessos_pets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    remetente_usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
    )

    mensagem = db.Column(db.Text, nullable=False)

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False,
    )
