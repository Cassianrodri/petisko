from datetime import datetime

from app.extt import db


class ConsultaResponsavel(db.Model):
    __tablename__ = "consultas_responsaveis"

    id = db.Column(db.Integer, primary_key=True)
    pet_id = db.Column(
        db.Integer,
        db.ForeignKey("pets.id"),
        nullable=False,
        index=True,
    )
    data_consulta = db.Column(db.DateTime, nullable=False)
    veterinario = db.Column(db.String(150), nullable=False)
    motivo = db.Column(db.String(255), nullable=True)
    observacoes = db.Column(db.Text, nullable=True)
    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False,
    )
