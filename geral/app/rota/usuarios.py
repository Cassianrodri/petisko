from flask import Blueprint, request, jsonify
from sqlalchemy import func
from werkzeug.security import generate_password_hash

from app.extt import db
from app.modelo.usuario import Usuario
from app.seguranca.permissoes import ADMIN_EMAIL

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
    if tipo != "tutor":
        return jsonify({
            "erro": "Tipo de conta inválido"
        }), 400

    email = email.strip().lower()
    if email == ADMIN_EMAIL or Usuario.query.filter(
        func.lower(Usuario.email) == email
    ).first():
        return jsonify({
            "erro": "E-mail já cadastrado"
        }), 409

    if cpf:
        cpf_existente = Usuario.query.filter_by(cpf=cpf).first()
    else:
        cpf_existente = None

    if cpf_existente:
        return jsonify({
            "erro": "CPF já cadastrado"
        }), 409

    usuario = Usuario(
        nome=nome.strip(),
        email=email,
        senha=generate_password_hash(senha),
        telefone=dados.get("telefone"),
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