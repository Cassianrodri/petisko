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
from app.modelo.push_subscription import PushSubscription
from app.servico.notificacoes_canais import canais_disponiveis
from app.seguranca.permissoes import (
    ADMIN_EMAIL,
    ADMIN_IDENTITY,
    sessao_administrador,
)
from app.uti.validators import (
    formatar_cpf,
    normalizar_cpf,
    validar_cpf,
    validar_telefone,
)


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def representar_usuario(usuario):
    return {
        "id": usuario.id,
        "nome": usuario.nome,
        "email": usuario.email,
        "telefone": usuario.telefone,
        "cidade": usuario.cidade,
        "cpf": usuario.cpf,
        "tipo": usuario.tipo,
        "preferencias": {
            "email": usuario.pref_email,
            "push": usuario.pref_push,
            "whatsapp": usuario.pref_whatsapp,
        },
        "canais_disponiveis": canais_disponiveis(),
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

    email = email.strip().lower()
    if email == ADMIN_EMAIL:
        return jsonify({"erro": "E-mail já cadastrado"}), 409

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

    usuario_existente = Usuario.query.filter(
        func.lower(Usuario.email) == email
    ).first()
    if usuario_existente:
        return jsonify({"erro": "E-mail já cadastrado"}), 409

    if cpf and Usuario.query.filter(
        Usuario.cpf.in_((cpf, formatar_cpf(cpf)))
    ).first():
        return jsonify({
            "erro": "CPF já cadastrado"
        }), 409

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
    cidade = dados.get("cidade", usuario.cidade)
    cpf = dados.get("cpf", usuario.cpf)

    if not isinstance(nome, str) or not nome.strip():
        return jsonify({"erro": "Nome é obrigatório"}), 400
    if not isinstance(email, str) or not email.strip():
        return jsonify({"erro": "E-mail é obrigatório"}), 400
    if telefone is not None and not isinstance(telefone, str):
        return jsonify({"erro": "Telefone inválido"}), 400
    if cidade is not None and not isinstance(cidade, str):
        return jsonify({"erro": "Cidade inválida"}), 400
    if isinstance(cidade, str) and len(cidade.strip()) > 120:
        return jsonify({"erro": "Cidade deve ter no máximo 120 caracteres."}), 400
    if cpf is not None and not isinstance(cpf, str):
        return jsonify({"erro": "CPF inválido"}), 400

    email = email.strip().lower()
    if email == ADMIN_EMAIL:
        return jsonify({"erro": "E-mail já cadastrado"}), 409
    telefone = telefone.strip() if telefone else None
    cidade = cidade.strip() if cidade else None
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

    email_existente = Usuario.query.filter(
        func.lower(Usuario.email) == email,
        Usuario.id != usuario.id,
    ).first()
    if email_existente:
        return jsonify({"erro": "E-mail já cadastrado"}), 409

    if cpf and Usuario.query.filter(
        Usuario.cpf.in_((cpf, formatar_cpf(cpf))),
        Usuario.id != usuario.id,
    ).first():
        return jsonify({"erro": "CPF já cadastrado"}), 409

    usuario.nome = nome.strip()
    usuario.email = email
    usuario.telefone = telefone
    usuario.cidade = cidade
    usuario.cpf = cpf
    db.session.commit()

    return jsonify({
        "mensagem": "Perfil atualizado com sucesso",
        "usuario": representar_usuario(usuario),
    }), 200


@auth_bp.route("/configuracoes", methods=["PUT"])
@jwt_required()
def atualizar_configuracoes():
    if sessao_administrador():
        return jsonify({
            "erro": "As configurações administrativas não podem ser alteradas."
        }), 403

    usuario = obter_usuario_tutor(get_jwt_identity())
    if not usuario:
        return jsonify({"erro": "Usuário não encontrado."}), 404

    dados = request.get_json()
    if not isinstance(dados, dict):
        return jsonify({"erro": "Dados de configuração inválidos."}), 400

    nome = dados.get("nome", usuario.nome)
    email = dados.get("email", usuario.email)
    telefone = dados.get("telefone", usuario.telefone)
    cidade = dados.get("cidade", usuario.cidade)
    if not isinstance(nome, str) or not nome.strip():
        return jsonify({"erro": "Nome é obrigatório."}), 400
    if not isinstance(email, str) or not email.strip():
        return jsonify({"erro": "E-mail é obrigatório."}), 400
    if telefone is not None and not isinstance(telefone, str):
        return jsonify({"erro": "Telefone inválido."}), 400
    if cidade is not None and not isinstance(cidade, str):
        return jsonify({"erro": "Cidade inválida."}), 400
    if isinstance(cidade, str) and len(cidade.strip()) > 120:
        return jsonify({
            "erro": "Cidade deve ter no máximo 120 caracteres."
        }), 400

    nome = nome.strip()
    email = email.strip().lower()
    telefone = telefone.strip() if telefone else None
    cidade = cidade.strip() if cidade else None
    if telefone and not validar_telefone(telefone):
        return jsonify({
            "erro": "Informe um telefone brasileiro válido com DDD."
        }), 400
    if email == ADMIN_EMAIL:
        return jsonify({"erro": "E-mail já cadastrado."}), 409
    email_existente = Usuario.query.filter(
        func.lower(Usuario.email) == email,
        Usuario.id != usuario.id,
    ).first()
    if email_existente:
        return jsonify({"erro": "E-mail já cadastrado."}), 409

    preferencias = {
        "email": dados.get("pref_email", usuario.pref_email),
        "push": dados.get("pref_push", usuario.pref_push),
        "whatsapp": dados.get("pref_whatsapp", usuario.pref_whatsapp),
    }
    if any(type(valor) is not bool for valor in preferencias.values()):
        return jsonify({"erro": "As preferências devem ser booleanas."}), 400

    canais = canais_disponiveis()
    indisponivel = [
        canal
        for canal, habilitado in preferencias.items()
        if habilitado and not canais[canal]
    ]
    if indisponivel:
        return jsonify({
            "erro": (
                "Configure os canais antes de ativá-los: "
                + ", ".join(indisponivel)
                + "."
            )
        }), 503
    if preferencias["whatsapp"] and not telefone:
        return jsonify({
            "erro": "Informe um telefone válido para ativar o WhatsApp."
        }), 400
    if preferencias["push"] and not PushSubscription.query.filter_by(
        usuario_id=usuario.id
    ).first():
        return jsonify({
            "erro": "Ative este dispositivo para receber notificações Push."
        }), 400

    senha_atual = dados.get("senha_atual")
    nova_senha = dados.get("nova_senha")
    if senha_atual or nova_senha:
        if not isinstance(senha_atual, str) or not isinstance(nova_senha, str):
            return jsonify({
                "erro": "Informe a senha atual e a nova senha."
            }), 400
        if len(nova_senha) < 6:
            return jsonify({
                "erro": "A nova senha deve ter pelo menos 6 caracteres."
            }), 400
        if not check_password_hash(usuario.senha, senha_atual):
            return jsonify({"erro": "Senha atual incorreta."}), 401
        usuario.senha = generate_password_hash(nova_senha)

    usuario.nome = nome
    usuario.email = email
    usuario.telefone = telefone
    usuario.cidade = cidade
    usuario.pref_email = preferencias["email"]
    usuario.pref_push = preferencias["push"]
    usuario.pref_whatsapp = preferencias["whatsapp"]
    db.session.commit()

    return jsonify({
        "mensagem": "Configurações salvas com sucesso.",
        "usuario": representar_usuario(usuario),
    }), 200
