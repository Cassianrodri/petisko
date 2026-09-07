from app.extt import db
from datetime import datetime


class Veterinario(db.Model):
    __tablename__ = "veterinarios"

    # ID do veterinário
    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Usuário relacionado ao veterinário
    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False,
        unique=True
    )

    # Número do CRMV
    crmv = db.Column(
        db.String(30),
        unique=True,
        nullable=False
    )

    # Especialidade do veterinário
    especialidade = db.Column(
        db.String(100),
        nullable=True
    )

    # Telefone profissional
    telefone_profissional = db.Column(
        db.String(20),
        nullable=True
    )

    # Endereço profissional
    endereco = db.Column(
        db.String(255),
        nullable=True
    )

    # Cidade
    cidade = db.Column(
        db.String(100),
        nullable=True
    )

    # Estado
    estado = db.Column(
        db.String(2),
        nullable=True
    )

    # Descrição / apresentação
    descricao = db.Column(
        db.Text,
        nullable=True
    )

    # Foto do veterinário
    foto = db.Column(
        db.String(255),
        nullable=True
    )

    # Data de criação do cadastro
    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )