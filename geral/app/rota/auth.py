from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity,
)
from werkzeug.security import generate_password_hash, check_password_hash

from app.extt import db
from app.modelo.animal_perdido import AnimalPerdido
from app.modelo.consulta import Consulta
from app.modelo.notificacao import Notificacao
from app.modelo.pet import Pet
from app.modelo.petshop import PetShop
from app.modelo.usuario import Usuario
from app.modelo.veterinario import Veterinario
from app.seguranca.permissoes import exigir_tipo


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
        "veterinario",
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


@auth_bp.route("/perfil", methods=["DELETE"])
@exigir_tipo("veterinario")
def excluir_conta_veterinario():
    usuario_id = get_jwt_identity()
    usuario = Usuario.query.get(usuario_id)
    if not usuario:
        return jsonify({"erro": "Usuário não encontrado"}), 404

    if Pet.query.filter_by(usuario_id=usuario.id).first():
        return jsonify({
            "erro": (
                "A conta ainda possui pets cadastrados. Remova ou transfira "
                "esses cadastros antes de excluir a conta."
            )
        }), 409

    veterinario = Veterinario.query.filter_by(
        usuario_id=usuario.id
    ).first()
    if veterinario:
        tem_consultas = Consulta.query.filter_by(
            veterinario_id=veterinario.id
        ).first()
        if tem_consultas:
            veterinario.usuario_id = None
            veterinario.telefone_profissional = None
            veterinario.endereco = None
            veterinario.cidade = None
            veterinario.estado = None
            veterinario.descricao = None
            veterinario.foto = None
        else:
            db.session.delete(veterinario)

    db.session.query(AnimalPerdido).filter_by(
        usuario_id=usuario.id
    ).delete(synchronize_session=False)
    db.session.query(Notificacao).filter_by(
        usuario_id=usuario.id
    ).delete(synchronize_session=False)
    db.session.query(PetShop).filter_by(
        usuario_id=usuario.id
    ).delete(synchronize_session=False)
    db.session.delete(usuario)
    db.session.commit()

    return jsonify({
        "mensagem": (
            "Conta excluída. Consultas e registros de vacinação foram "
            "preservados; os dados pessoais do cadastro profissional foram "
            "removidos."
        )
    }), 200