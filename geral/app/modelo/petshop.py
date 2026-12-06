from app.extt import db
from datetime import datetime


class PetShop(db.Model):
    __tablename__ = "petshops"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=True,
        index=True
    )

    nome_fantasia = db.Column(
        db.String(150),
        nullable=False
    )

    tipo_estabelecimento = db.Column(
        db.String(20),
        nullable=False,
        default="petshop",
        server_default="petshop",
    )

    razao_social = db.Column(
        db.String(200),
        nullable=True
    )

    cnpj = db.Column(
        db.String(18),
        unique=True,
        nullable=True
    )

    telefone = db.Column(
        db.String(20),
        nullable=True
    )

    email = db.Column(
        db.String(120),
        nullable=True
    )

    endereco = db.Column(
        db.String(255),
        nullable=False
    )

    numero = db.Column(
        db.String(20),
        nullable=True
    )

    bairro = db.Column(
        db.String(100),
        nullable=True
    )

    cidade = db.Column(
        db.String(100),
        nullable=False
    )

    estado = db.Column(
        db.String(2),
        nullable=False
    )

    cep = db.Column(
        db.String(10),
        nullable=True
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

    horario_funcionamento = db.Column(
        db.Text,
        nullable=True
    )

    foto = db.Column(
        db.String(255),
        nullable=True
    )

    ativo = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )