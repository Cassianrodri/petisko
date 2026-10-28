
from functools import wraps

from flask import jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.modelo.usuario import Usuario


def exigir_tipo(*tipos_permitidos):

    def decorator(func):

        @wraps(func)
        @jwt_required()
        def wrapper(*args, **kwargs):

            usuario_id = get_jwt_identity()

            try:
                usuario_id = int(usuario_id)
            except (TypeError, ValueError):
                return jsonify({
                    "erro": "Token inválido"
                }), 401

            usuario = Usuario.query.get(usuario_id)

            if not usuario:
                return jsonify({
                    "erro": "Usuário não encontrado"
                }), 404

            if usuario.tipo not in tipos_permitidos:
                return jsonify({
                    "erro": "Acesso negado",
                    "mensagem": "Você não possui permissão para realizar esta ação."
                }), 403

            return func(*args, **kwargs)

        return wrapper

    return decorator

