
from functools import wraps
import os

from flask import jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from app.extt import db
from app.modelo.usuario import Usuario

ADMIN_EMAIL = os.getenv(
    "PETISKO_ADMIN_EMAIL",
    "petiskosuporte@gmail.com",
).strip().lower()
ADMIN_IDENTITY = "petisko-admin"


def sessao_administrador():
    return (
        get_jwt_identity() == ADMIN_IDENTITY
        and get_jwt().get("tipo") == "admin"
    )


def exigir_tipo(*tipos_permitidos):

    def decorator(func):

        @wraps(func)
        @jwt_required()
        def wrapper(*args, **kwargs):
            if sessao_administrador():
                if "admin" in tipos_permitidos:
                    return func(*args, **kwargs)
                return jsonify({
                    "erro": "Acesso negado",
                    "mensagem": "Você não possui permissão para realizar esta ação."
                }), 403

            usuario_id = get_jwt_identity()

            try:
                usuario_id = int(usuario_id)
            except (TypeError, ValueError):
                return jsonify({
                    "erro": "Token inválido"
                }), 401

            usuario = db.session.get(Usuario, usuario_id)

            if not usuario:
                return jsonify({
                    "erro": "Usuário não encontrado"
                }), 404

            if (
                usuario.tipo not in tipos_permitidos
                or usuario.email.strip().lower() == ADMIN_EMAIL
            ):
                return jsonify({
                    "erro": "Acesso negado",
                    "mensagem": "Você não possui permissão para realizar esta ação."
                }), 403

            return func(*args, **kwargs)

        return wrapper

    return decorator

