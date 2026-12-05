from flask import Blueprint, request, jsonify
from sqlalchemy import func
from werkzeug.security import generate_password_hash

from app.extt import db
from app.modelo.usuario import Usuario
<<<<<<< HEAD
from app.seguranca.permissoes import ADMIN_EMAIL
=======
from app.uti.validators import (
    formatar_cpf,
    normalizar_cpf,
    validar_cpf,
    validar_telefone,
)
>>>>>>> 6090b4e (formato)

usuario_bp = Blueprint("usuario", __name__, url_prefix="/api/usuarios")


@usuario_bp.route("", methods=["POST"])
def cadastrar_usuario():
    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    nome = dados.get("nome")
    email = dados.get("email")
    senha = dados.get("senha")
    tipo = dados.get("tipo", "tutor")

    if not isinstance(nome, str) or not nome.strip() or not isinstance(email, str) or not email.strip() or not isinstance(senha, str) or not senha:
        return jsonify({
            "erro": "Nome, email e senha são obrigatórios"
        }), 400

    cpf = dados.get("cpf")
<<<<<<< HEAD
    if tipo != "tutor":
=======
    telefone = dados.get("telefone")
    if not isinstance(tipo, str) or tipo not in {
        "tutor",
        "petshop",
    }:
>>>>>>> 6090b4e (formato)
        return jsonify({
            "erro": "Tipo de conta inválido"
        }), 400

<<<<<<< HEAD
    email = email.strip().lower()
    if email == ADMIN_EMAIL or Usuario.query.filter(
        func.lower(Usuario.email) == email
    ).first():
=======
    if telefone is not None and not isinstance(telefone, str):
        return jsonify({"erro": "Telefone inválido"}), 400
    if cpf is not None and not isinstance(cpf, str):
        return jsonify({"erro": "CPF inválido"}), 400

    telefone = telefone.strip() if telefone else None
    cpf = cpf.strip() if cpf else None
    if telefone and not validar_telefone(telefone):
        return jsonify({
            "erro": "Informe um telefone brasileiro válido com DDD"
        }), 400
    if cpf and not validar_cpf(cpf):
        return jsonify({"erro": "Informe um CPF válido"}), 400
    if cpf:
        cpf = normalizar_cpf(cpf)

    if Usuario.query.filter_by(email=email).first():
>>>>>>> 6090b4e (formato)
        return jsonify({
            "erro": "E-mail já cadastrado"
        }), 409

    if cpf:
        cpf_existente = Usuario.query.filter(
            Usuario.cpf.in_((cpf, formatar_cpf(cpf)))
        ).first()
    else:
        cpf_existente = None

    if cpf_existente:
        return jsonify({
            "erro": "CPF já cadastrado"
        }), 409

    usuario = Usuario(
<<<<<<< HEAD
        nome=nome.strip(),
        email=email,
        senha=generate_password_hash(senha),
        telefone=dados.get("telefone"),
        cpf=cpf,
        tipo="tutor",
    )
=======
    nome=nome,
    email=email,
    senha=generate_password_hash(senha),
    telefone=telefone,
    cpf=cpf,
    tipo=tipo
)
>>>>>>> 6090b4e (formato)

    db.session.add(usuario)
    db.session.commit()

    return jsonify({
        "mensagem": "Usuário cadastrado com sucesso",
        "usuario": {
            "id": usuario.id,
            "nome": usuario.nome,
            "email": usuario.email,
            "tipo": usuario.tipo
        }
    }), 201