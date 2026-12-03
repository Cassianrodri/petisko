from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extt import db
from app.modelo.notificacao import Notificacao


notificacoes_bp = Blueprint(
    "notificacoes",
    __name__,
    url_prefix="/api/notificacoes",
)


def _usuario_id():
    verify_jwt_in_request()
    return int(get_jwt_identity())


def _serializar(notificacao):
    return {
        "id": notificacao.id,
        "pet_id": notificacao.pet_id,
        "titulo": notificacao.titulo,
        "mensagem": notificacao.mensagem,
        "tipo": notificacao.tipo,
        "evento_em": (
            notificacao.evento_em.isoformat(sep=" ")
            if notificacao.evento_em
            else None
        ),
        "lida": notificacao.lida,
        "criado_em": notificacao.criado_em.isoformat(sep=" "),
    }


@notificacoes_bp.route("", methods=["GET"])
def listar_notificacoes():
    usuario_id = _usuario_id()
    notificacoes = Notificacao.query.filter_by(
        usuario_id=usuario_id
    ).order_by(
        Notificacao.criado_em.desc(),
        Notificacao.id.desc(),
    ).limit(50).all()
    return jsonify({
        "notificacoes": [
            _serializar(notificacao)
            for notificacao in notificacoes
        ],
        "nao_lidas": sum(notificacao.lida is False for notificacao in notificacoes),
    }), 200


@notificacoes_bp.route("/lidas", methods=["POST"])
def marcar_todas_lidas():
    usuario_id = _usuario_id()
    Notificacao.query.filter_by(
        usuario_id=usuario_id,
        lida=False,
    ).update({"lida": True}, synchronize_session=False)
    db.session.commit()
    return jsonify({"mensagem": "Notificações marcadas como lidas."}), 200


@notificacoes_bp.route("/<int:notificacao_id>/lida", methods=["POST"])
def marcar_lida(notificacao_id):
    usuario_id = _usuario_id()
    notificacao = Notificacao.query.filter_by(
        id=notificacao_id,
        usuario_id=usuario_id,
    ).first()
    if not notificacao:
        return jsonify({"erro": "Notificação não encontrada."}), 404

    notificacao.lida = True
    db.session.commit()
    return jsonify({"mensagem": "Notificação marcada como lida."}), 200