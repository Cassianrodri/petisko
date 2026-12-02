from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity,
)
from werkzeug.security import generate_password_hash, check_password_hash

from app.extt import db
from app.modelo.usuario import Usuario


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)



@auth_bp.route("/cadastro", methods=["POST"])
def cadastrar_usuario():

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    nome = dados.get("nome")
    email = dados.get("email")
    senha = dados.get("senha")
    telefone = dados.get("telefone")
    cpf = dados.get("cpf")
    tipo = dados.get("tipo", "tutor")

    if not nome or not email or not senha:
        return jsonify({
            "erro": "Nome, e-mail e senha são obrigatórios"
        }), 400

    if not isinstance(tipo, str) or tipo not in {
        "tutor",
        "petshop",
    }:
        return jsonify({
            "erro": "Tipo de conta inválido"
        }), 400

    usuario_existente = Usuario.query.filter_by(
        email=email
    ).first()

    if usuario_existente:
        return jsonify({
            "erro": "E-mail já cadastrado"
        }), 409

    if cpf and Usuario.query.filter_by(cpf=cpf).first():
        return jsonify({
            "erro": "CPF já cadastrado"
        }), 409

    usuario = Usuario(
        nome=nome,
        email=email,
        senha=generate_password_hash(senha),
        telefone=telefone,
        cpf=cpf,
        tipo=tipo
    )

    db.session.add(usuario)
    db.session.commit()

    return jsonify({
        "mensagem": "Usuário cadastrado com sucesso",
        "usuario": {
            "id": usuario.id,
            "nome": usuario.nome,
            "email": usuario.email,
            "telefone": usuario.telefone,
            "cpf": usuario.cpf,
            "tipo": usuario.tipo
        }
    }), 201



@auth_bp.route("/login", methods=["POST"])
def login():

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    email = dados.get("email")
    senha = dados.get("senha")

    if not email or not senha:
        return jsonify({
            "erro": "E-mail e senha são obrigatórios"
        }), 400

    usuario = Usuario.query.filter_by(
        email=email
    ).first()

    if not usuario:
        return jsonify({
            "erro": "E-mail ou senha inválidos"
        }), 401

    if not check_password_hash(usuario.senha, senha):
        return jsonify({
            "erro": "E-mail ou senha inválidos"
        }), 401

    token = create_access_token(
        identity=str(usuario.id)
    )
    refresh_token = create_refresh_token(
        identity=str(usuario.id)
    )

    return jsonify({
        "mensagem": "Login realizado com sucesso",
        "access_token": token,
        "refresh_token": refresh_token,
        "usuario": {
            "id": usuario.id,
            "nome": usuario.nome,
            "email": usuario.email,
            "telefone": usuario.telefone,
            "cpf": usuario.cpf,
            "tipo": usuario.tipo
        }
    }), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def atualizar_token():
    usuario_id = get_jwt_identity()
    usuario = db.session.get(Usuario, usuario_id)
    if not usuario:
        return jsonify({
            "erro": "Usuário não encontrado"
        }), 404

    return jsonify({
        "access_token": create_access_token(identity=str(usuario.id))
    }), 200




@auth_bp.route("/perfil", methods=["GET"])
@jwt_required()
def perfil():

    usuario_id = get_jwt_identity()

    usuario = Usuario.query.get(usuario_id)

    if not usuario:
        return jsonify({
            "erro": "Usuário não encontrado"
        }), 404

    return jsonify({
        "id": usuario.id,
        "nome": usuario.nome,
        "email": usuario.email,
        "telefone": usuario.telefone,
        "cpf": usuario.cpf,
        "tipo": usuario.tipo
    }), 200


@auth_bp.route("/perfil", methods=["PUT"])
@jwt_required()
def atualizar_perfil():
    usuario_id = get_jwt_identity()
    usuario = Usuario.query.get(usuario_id)

    if not usuario:
        return jsonify({"erro": "Usuário não encontrado"}), 404

    dados = request.get_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados"}), 400

    nome = dados.get("nome", usuario.nome)
    email = dados.get("email", usuario.email)
    telefone = dados.get("telefone", usuario.telefone)
    cpf = dados.get("cpf", usuario.cpf)

    if not isinstance(nome, str) or not nome.strip():
        return jsonify({"erro": "Nome é obrigatório"}), 400
    if not isinstance(email, str) or not email.strip():
        return jsonify({"erro": "E-mail é obrigatório"}), 400
    if telefone is not None and not isinstance(telefone, str):
        return jsonify({"erro": "Telefone inválido"}), 400
    if cpf is not None and not isinstance(cpf, str):
        return jsonify({"erro": "CPF inválido"}), 400

    email = email.strip()
    cpf = cpf.strip() if cpf else None
    cpf = cpf or None
    email_existente = Usuario.query.filter(
        Usuario.email == email,
        Usuario.id != usuario.id
    ).first()
    if email_existente:
        return jsonify({"erro": "E-mail já cadastrado"}), 409

    if cpf and Usuario.query.filter(
        Usuario.cpf == cpf,
        Usuario.id != usuario.id
    ).first():
        return jsonify({"erro": "CPF já cadastrado"}), 409

    usuario.nome = nome.strip()
    usuario.email = email
    usuario.telefone = telefone.strip() if telefone else None
    usuario.cpf = cpf
    db.session.commit()

    return jsonify({
        "mensagem": "Perfil atualizado com sucesso",
        "usuario": {
            "id": usuario.id,
            "nome": usuario.nome,
            "email": usuario.email,
            "telefone": usuario.telefone,
            "cpf": usuario.cpf,
            "tipo": usuario.tipo
        }
    }), 200
