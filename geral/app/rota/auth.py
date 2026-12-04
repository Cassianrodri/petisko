import hmac

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt_identity,
    jwt_required,
)
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from app.extt import db
from app.modelo.usuario import Usuario
<<<<<<< HEAD
from app.seguranca.permissoes import (
    ADMIN_EMAIL,
    ADMIN_IDENTITY,
    sessao_administrador,
=======
from app.uti.validators import (
    formatar_cpf,
    normalizar_cpf,
    validar_cpf,
    validar_telefone,
)


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
>>>>>>> 6090b4e (formato)
)


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def representar_usuario(usuario):
    return {
        "id": usuario.id,
        "nome": usuario.nome,
        "email": usuario.email,
        "telefone": usuario.telefone,
        "cpf": usuario.cpf,
        "tipo": usuario.tipo,
    }


def representar_administrador():
    return {
        "id": ADMIN_IDENTITY,
        "nome": "Administrador PETisko",
        "email": ADMIN_EMAIL,
        "telefone": None,
        "cpf": None,
        "tipo": "admin",
    }


def criar_tokens_administrador():
    claims = {"tipo": "admin"}
    return {
        "access_token": create_access_token(
            identity=ADMIN_IDENTITY,
            additional_claims=claims,
        ),
        "refresh_token": create_refresh_token(
            identity=ADMIN_IDENTITY,
            additional_claims=claims,
        ),
        "usuario": representar_administrador(),
    }


def obter_usuario_tutor(identity):
    try:
        usuario_id = int(identity)
    except (TypeError, ValueError):
        return None

    usuario = db.session.get(Usuario, usuario_id)
    if (
        usuario
        and usuario.tipo == "tutor"
        and usuario.email.strip().lower() != ADMIN_EMAIL
    ):
        return usuario
    return None


@auth_bp.route("/cadastro", methods=["POST"])
def cadastrar_usuario():
    dados = request.get_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados"}), 400

    nome = dados.get("nome")
    email = dados.get("email")
    senha = dados.get("senha")
    telefone = dados.get("telefone")
    cpf = dados.get("cpf")
    tipo = dados.get("tipo", "tutor")

    if not isinstance(nome, str) or not nome.strip() or not isinstance(email, str) or not email.strip() or not isinstance(senha, str) or not senha:
        return jsonify({
            "erro": "Nome, e-mail e senha são obrigatórios"
        }), 400

    if tipo != "tutor":
        return jsonify({"erro": "Tipo de conta inválido"}), 400

<<<<<<< HEAD
    email = email.strip().lower()
    if email == ADMIN_EMAIL:
        return jsonify({"erro": "E-mail já cadastrado"}), 409

    usuario_existente = Usuario.query.filter(
        func.lower(Usuario.email) == email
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

    usuario_existente = Usuario.query.filter_by(
        email=email
>>>>>>> 6090b4e (formato)
    ).first()
    if usuario_existente:
        return jsonify({"erro": "E-mail já cadastrado"}), 409

<<<<<<< HEAD
    if cpf and Usuario.query.filter_by(cpf=cpf).first():
        return jsonify({"erro": "CPF já cadastrado"}), 409
=======
    if cpf and Usuario.query.filter(
        Usuario.cpf.in_((cpf, formatar_cpf(cpf)))
    ).first():
        return jsonify({
            "erro": "CPF já cadastrado"
        }), 409
>>>>>>> 6090b4e (formato)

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
        "usuario": representar_usuario(usuario),
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    dados = request.get_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados"}), 400

    email = dados.get("email")
    senha = dados.get("senha")
    if not isinstance(email, str) or not email.strip() or not isinstance(senha, str) or not senha:
        return jsonify({
            "erro": "E-mail e senha são obrigatórios"
        }), 400

    email = email.strip().lower()
    if email == ADMIN_EMAIL:
        admin_password = current_app.config.get("PETISKO_ADMIN_PASSWORD")
        if (
            isinstance(admin_password, str)
            and admin_password
            and hmac.compare_digest(senha, admin_password)
        ):
            return jsonify({
                "mensagem": "Login realizado com sucesso",
                **criar_tokens_administrador(),
            }), 200
        return jsonify({"erro": "E-mail ou senha inválidos"}), 401

    usuario = Usuario.query.filter(
        func.lower(Usuario.email) == email
    ).first()
    if (
        not usuario
        or usuario.tipo != "tutor"
        or not check_password_hash(usuario.senha, senha)
    ):
        return jsonify({"erro": "E-mail ou senha inválidos"}), 401

    identity = str(usuario.id)
    return jsonify({
        "mensagem": "Login realizado com sucesso",
        "access_token": create_access_token(identity=identity),
        "refresh_token": create_refresh_token(identity=identity),
        "usuario": representar_usuario(usuario),
    }), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def atualizar_token():
    identity = get_jwt_identity()
    if sessao_administrador():
        return jsonify({
            "access_token": create_access_token(
                identity=ADMIN_IDENTITY,
                additional_claims={"tipo": "admin"},
            )
        }), 200

    usuario = obter_usuario_tutor(identity)
    if not usuario:
        return jsonify({"erro": "Sessão inválida"}), 401

    return jsonify({
        "access_token": create_access_token(identity=str(usuario.id))
    }), 200


@auth_bp.route("/perfil", methods=["GET"])
@jwt_required()
def perfil():
    if sessao_administrador():
        return jsonify(representar_administrador()), 200

    usuario = obter_usuario_tutor(get_jwt_identity())
    if not usuario:
        return jsonify({"erro": "Usuário não encontrado"}), 404

    return jsonify(representar_usuario(usuario)), 200


@auth_bp.route("/perfil", methods=["PUT"])
@jwt_required()
def atualizar_perfil():
    if sessao_administrador():
        return jsonify({
            "erro": "O perfil administrativo não pode ser alterado"
        }), 403

    usuario = obter_usuario_tutor(get_jwt_identity())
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

<<<<<<< HEAD
    email = email.strip().lower()
    if email == ADMIN_EMAIL:
        return jsonify({"erro": "E-mail já cadastrado"}), 409
    cpf = cpf.strip() if cpf else None
=======
    email = email.strip()
    telefone = telefone.strip() if telefone else None
    cpf = cpf.strip() if cpf else None
    cpf = cpf or None
    if telefone and not validar_telefone(telefone):
        return jsonify({
            "erro": "Informe um telefone brasileiro válido com DDD"
        }), 400
    if cpf and not validar_cpf(cpf):
        return jsonify({"erro": "Informe um CPF válido"}), 400
    if cpf:
        cpf = normalizar_cpf(cpf)

>>>>>>> 6090b4e (formato)
    email_existente = Usuario.query.filter(
        func.lower(Usuario.email) == email,
        Usuario.id != usuario.id,
    ).first()
    if email_existente:
        return jsonify({"erro": "E-mail já cadastrado"}), 409

    if cpf and Usuario.query.filter(
<<<<<<< HEAD
        Usuario.cpf == cpf,
        Usuario.id != usuario.id,
=======
        Usuario.cpf.in_((cpf, formatar_cpf(cpf))),
        Usuario.id != usuario.id
>>>>>>> 6090b4e (formato)
    ).first():
        return jsonify({"erro": "CPF já cadastrado"}), 409

    usuario.nome = nome.strip()
    usuario.email = email
    usuario.telefone = telefone
    usuario.cpf = cpf
    db.session.commit()

    return jsonify({
        "mensagem": "Perfil atualizado com sucesso",
        "usuario": representar_usuario(usuario),
    }), 200
