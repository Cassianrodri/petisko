from datetime import datetime, timezone

from app.extt import db


class TokenRecuperacaoSenha(db.Model):
    __tablename__ = "tokens_recuperacao_senha"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )
    expira_em = db.Column(db.DateTime, nullable=False)
    utilizado_em = db.Column(db.DateTime, nullable=True)
