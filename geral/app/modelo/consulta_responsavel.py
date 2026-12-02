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
    motivo = db.Column(db.String(255), nullable=True)
    diagnostico = db.Column(db.Text, nullable=True)
    tratamento = db.Column(db.Text, nullable=True)
    observacoes = db.Column(db.Text, nullable=True)
    retorno = db.Column(db.Date, nullable=True)
    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False,
    )
