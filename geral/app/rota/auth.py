import hashlib
import hmac
import html
import re
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.parse import quote, urlsplit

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
from app.modelo.push_subscription import PushSubscription
from app.modelo.token_recuperacao_senha import TokenRecuperacaoSenha
from app.servico.email import SMTPNaoConfigurado, enviar_email, smtp_configurado
from app.servico.notificacoes_canais import canais_disponiveis
=======
>>>>>>> 33462d3 (q)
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

<<<<<<< HEAD
=======
auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

>>>>>>> 33462d3 (q)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TEMPO_EXPIRACAO_RECUPERACAO = timedelta(minutes=30)
INTERVALO_REENVIO_RECUPERACAO = timedelta(minutes=1)


def agora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def invalidar_token_recuperacao_senha(usuario_id):
    token = TokenRecuperacaoSenha.query.filter_by(
        usuario_id=usuario_id
    ).first()
    if token and token.utilizado_em is None:
        token.utilizado_em = agora_utc()


def obter_url_publica():
    url_configurada = current_app.config.get("PUBLIC_BASE_URL")
    if (
        current_app.config.get("APP_ENV") == "production"
        and not url_configurada
    ):
        return None

    url = (url_configurada or request.url_root).rstrip("/")
    try:
        parsed_url = urlsplit(url)
    except ValueError:
        return None

    if (
        parsed_url.scheme not in {"http", "https"}
        or not parsed_url.netloc
        or parsed_url.username
        or parsed_url.password
        or parsed_url.query
        or parsed_url.fragment
        or (
            current_app.config.get("APP_ENV") == "production"
            and parsed_url.scheme != "https"
        )
    ):
        return None
    return url


def resposta_recuperacao_senha():
    return jsonify({
        "mensagem": (
            "Se houver uma conta com este e-mail, enviaremos "
            "um link para redefinir a senha."
        )
    }), 202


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


@auth_bp.route("/recuperar-senha", methods=["POST"])
def solicitar_recuperacao_senha():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        return jsonify({"erro": "Informe o e-mail da sua conta."}), 400

    email = dados.get("email")
    if (
        not isinstance(email, str)
        or len(email.strip()) > 120
        or not EMAIL_PATTERN.fullmatch(email.strip())
    ):
        return jsonify({"erro": "Informe um e-mail válido."}), 400
    email = email.strip().lower()

    if not smtp_configurado():
        return jsonify({
            "erro": "A recuperação de senha está temporariamente indisponível."
        }), 503

    base_url = obter_url_publica()
    if not base_url:
        current_app.logger.error(
            "PUBLIC_BASE_URL ausente ou inválida para recuperação de senha."
        )
        return jsonify({
            "erro": "A recuperação de senha está temporariamente indisponível."
        }), 503

    usuario = Usuario.query.filter(
        func.lower(Usuario.email) == email,
        Usuario.tipo == "tutor",
    ).first()
    if not usuario:
        return resposta_recuperacao_senha()

    agora = agora_utc()
    token_salvo = TokenRecuperacaoSenha.query.filter_by(
        usuario_id=usuario.id
    ).first()
    if (
        token_salvo
        and token_salvo.utilizado_em is None
        and token_salvo.expira_em > agora
        and agora - token_salvo.criado_em < INTERVALO_REENVIO_RECUPERACAO
    ):
        return resposta_recuperacao_senha()

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    expira_em = agora + TEMPO_EXPIRACAO_RECUPERACAO
    if token_salvo:
        token_salvo.token_hash = token_hash
        token_salvo.criado_em = agora
        token_salvo.expira_em = expira_em
        token_salvo.utilizado_em = None
    else:
        token_salvo = TokenRecuperacaoSenha(
            usuario_id=usuario.id,
            token_hash=token_hash,
            criado_em=agora,
            expira_em=expira_em,
        )
        db.session.add(token_salvo)
    db.session.commit()

    url_recuperacao = (
        f"{base_url}/recuperar_senha.html"
        f"#token={quote(token, safe='')}"
    )
    mensagem = EmailMessage()
    mensagem["Subject"] = "Redefinição da senha do PETisko"
    mensagem["From"] = (
        f"PETisko <{current_app.config['SMTP_FROM_EMAIL']}>"
    )
    mensagem["To"] = usuario.email
    mensagem.set_content(
        f"Olá, {usuario.nome}.\n\n"
        "Recebemos uma solicitação para redefinir a senha da sua conta "
        "PETisko. Use o link abaixo em até 30 minutos:\n\n"
        f"{url_recuperacao}\n\n"
        "Se você não solicitou essa alteração, ignore este e-mail."
    )
    mensagem.add_alternative(
        "<p>Olá, "
        f"{html.escape(usuario.nome)}.</p>"
        "<p>Recebemos uma solicitação para redefinir a senha da sua conta "
        "PETisko. Use o link abaixo em até 30 minutos:</p>"
        f'<p><a href="{html.escape(url_recuperacao, quote=True)}">'
        "Redefinir senha</a></p>"
        "<p>Se você não solicitou essa alteração, ignore este e-mail.</p>",
        subtype="html",
    )

    try:
        destinatarios_recusados = enviar_email(mensagem)
    except SMTPNaoConfigurado:
        token_salvo.utilizado_em = agora_utc()
        db.session.commit()
        current_app.logger.exception(
            "SMTP deixou de estar configurado durante recuperação de senha."
        )
        return jsonify({
            "erro": "A recuperação de senha está temporariamente indisponível."
        }), 503
    except (OSError, smtplib.SMTPException):
        token_salvo.utilizado_em = agora_utc()
        db.session.commit()
        current_app.logger.exception(
            "Falha ao enviar e-mail de recuperação de senha."
        )
        return jsonify({
            "erro": "Não foi possível enviar o e-mail de recuperação agora."
        }), 502

    if destinatarios_recusados:
        token_salvo.utilizado_em = agora_utc()
        db.session.commit()
        current_app.logger.error(
            "SMTP recusou o destinatário de um e-mail de recuperação."
        )
        return jsonify({
            "erro": "Não foi possível enviar o e-mail de recuperação agora."
        }), 502

    return resposta_recuperacao_senha()


@auth_bp.route("/redefinir-senha", methods=["POST"])
def redefinir_senha():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        return jsonify({"erro": "Dados de redefinição inválidos."}), 400

    token = dados.get("token")
    nova_senha = dados.get("nova_senha")
    if not isinstance(token, str) or not token or len(token) > 256:
        return jsonify({"erro": "O link de recuperação é inválido ou expirou."}), 400
    if (
        not isinstance(nova_senha, str)
        or len(nova_senha) < 6
        or len(nova_senha) > 128
    ):
        return jsonify({
            "erro": "A nova senha deve ter entre 6 e 128 caracteres."
        }), 400

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    token_salvo = TokenRecuperacaoSenha.query.filter_by(
        token_hash=token_hash
    ).first()
    agora = agora_utc()
    if (
        not token_salvo
        or token_salvo.utilizado_em is not None
        or token_salvo.expira_em <= agora
    ):
        return jsonify({"erro": "O link de recuperação é inválido ou expirou."}), 400

    usuario = db.session.get(Usuario, token_salvo.usuario_id)
    if not usuario or usuario.tipo != "tutor":
        return jsonify({"erro": "O link de recuperação é inválido ou expirou."}), 400

    usuario.senha = generate_password_hash(nova_senha)
    token_salvo.utilizado_em = agora
    db.session.commit()
    return jsonify({
        "mensagem": "Senha redefinida com sucesso. Entre com a nova senha."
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
<<<<<<< HEAD
        Usuario.id != usuario.id,
=======
        Usuario.id != usuario.id
>>>>>>> 33462d3 (q)
    ).first():
        return jsonify({"erro": "CPF já cadastrado"}), 409

    email_alterado = email != usuario.email.strip().lower()
    if email_alterado:
        invalidar_token_recuperacao_senha(usuario.id)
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
    email_alterado = email != usuario.email.strip().lower()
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
    senha_alterada = False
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
        senha_alterada = True

    if email_alterado or senha_alterada:
        invalidar_token_recuperacao_senha(usuario.id)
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
