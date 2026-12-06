from datetime import datetime

from app.extt import db


class PushSubscription(db.Model):
    __tablename__ = "push_subscriptions"

    id = db.Column(db.Integer, primary_key=True)

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    endpoint = db.Column(db.Text, nullable=False)

    endpoint_hash = db.Column(db.String(64), nullable=False, unique=True)

    p256dh = db.Column(db.String(256), nullable=False)

    auth = db.Column(db.String(256), nullable=False)

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False,
    )
