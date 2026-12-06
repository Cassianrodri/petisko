from app.extt import db
from datetime import datetime


class AnimalPerdido(db.Model):
    __tablename__ = "animais_perdidos"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    pet_id = db.Column(
        db.Integer,
        db.ForeignKey("pets.id"),
        nullable=True
    )

    animal_nome = db.Column(db.String(100), nullable=True)

    animal_especie = db.Column(db.String(50), nullable=True)

    animal_raca = db.Column(db.String(100), nullable=True)

    animal_sexo = db.Column(db.String(20), nullable=True)

    animal_cor = db.Column(db.String(100), nullable=True)

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False
    )

    data_desaparecimento = db.Column(
        db.DateTime,
        nullable=False
    )

    local_desaparecimento = db.Column(
        db.String(255),
        nullable=False
    )

    cidade = db.Column(
        db.String(100),
        nullable=False
    )

    estado = db.Column(
        db.String(2),
        nullable=False
    )

    latitude = db.Column(
        db.Numeric(10, 7),
        nullable=True
    )

    longitude = db.Column(
        db.Numeric(10, 7),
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

    contato = db.Column(
        db.String(100),
        nullable=True
    )

    status = db.Column(
        db.Enum(
            "perdido",
            "encontrado",
            "cancelado"
        ),
        nullable=False,
        default="perdido"
    )

    resolvido = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false(),
    )

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    atualizado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )