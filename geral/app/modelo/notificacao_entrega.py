from datetime import datetime

from app.extt import db


class NotificacaoEntrega(db.Model):
    __tablename__ = "notificacoes_entregas"
    __table_args__ = (
        db.UniqueConstraint(
            "notificacao_id",
            "canal",
            "evento",
            name="uq_notificacao_canal_evento",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    notificacao_id = db.Column(
        db.Integer,
        db.ForeignKey("notificacoes.id", ondelete="CASCADE"),
        nullable=False,
    )

    canal = db.Column(db.String(20), nullable=False)

    evento = db.Column(db.String(20), nullable=False)

    tentado_em = db.Column(db.DateTime, nullable=True)

    enviado_em = db.Column(db.DateTime, nullable=True)

    erro = db.Column(db.String(500), nullable=True)
