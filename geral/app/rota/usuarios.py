from flask import Blueprint, request, jsonify
from sqlalchemy import func
from werkzeug.security import generate_password_hash

from app.extt import db
from app.modelo.usuario import Usuario
from app.seguranca.permissoes import ADMIN_EMAIL
from app.uti.validators import (
    formatar_cpf,
    normalizar_cpf,
    validar_cpf,
    validar_telefone,
)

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
    telefone = dados.get("telefone")
    if tipo != "tutor":
<<<<<<< HEAD
        return jsonify({"erro": "Tipo de conta inválido"}), 400
=======
        return jsonify({
            "erro": "Tipo de conta inválido"
        }), 400
>>>>>>> 33462d3 (q)

    email = email.strip().lower()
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

    if email == ADMIN_EMAIL or Usuario.query.filter(
        func.lower(Usuario.email) == email
    ).first():
        return jsonify({
            "erro": "E-mail já cadastrado"
        }), 409

    if cpf and Usuario.query.filter(
        Usuario.cpf.in_((cpf, formatar_cpf(cpf)))
    ).first():
        return jsonify({"erro": "CPF já cadastrado"}), 409

    usuario = Usuario(
        nome=nome.strip(),
        email=email,
        senha=generate_password_hash(senha),
        telefone=telefone,
        cpf=cpf,
        tipo="tutor",
    )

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