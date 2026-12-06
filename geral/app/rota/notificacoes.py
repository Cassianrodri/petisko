from urllib.parse import urlsplit

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extt import db
from app.modelo.notificacao import Notificacao
from app.modelo.push_subscription import PushSubscription
from app.servico.notificacoes_canais import canais_disponiveis, hash_endpoint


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


@notificacoes_bp.route("/push/chave-publica", methods=["GET"])
def chave_publica_push():
    if not canais_disponiveis()["push"]:
        return jsonify({"erro": "Push ainda não está configurado."}), 503
    return jsonify({
        "chave_publica": current_app.config["VAPID_PUBLIC_KEY"],
    }), 200


@notificacoes_bp.route("/push/inscricoes", methods=["POST"])
def registrar_inscricao_push():
    usuario_id = _usuario_id()
    if not canais_disponiveis()["push"]:
        return jsonify({"erro": "Push ainda não está configurado."}), 503

    dados = request.get_json(silent=True) or {}
    endpoint = dados.get("endpoint")
    keys = dados.get("keys")
    try:
        endpoint_parts = urlsplit(endpoint) if isinstance(endpoint, str) else None
    except ValueError:
        endpoint_parts = None
    if (
        not isinstance(endpoint, str)
        or len(endpoint) > 2048
        or not endpoint_parts
        or endpoint_parts.scheme != "https"
        or not endpoint_parts.netloc
        or not isinstance(keys, dict)
        or not isinstance(keys.get("p256dh"), str)
        or not keys["p256dh"]
        or not isinstance(keys.get("auth"), str)
        or not keys["auth"]
        or len(keys["p256dh"]) > 256
        or len(keys["auth"]) > 256
    ):
        return jsonify({"erro": "Inscrição Push inválida."}), 400

    endpoint_hash = hash_endpoint(endpoint)
    inscricao = PushSubscription.query.filter_by(
        endpoint_hash=endpoint_hash
    ).first()
    if inscricao and inscricao.usuario_id != usuario_id:
        return jsonify({"erro": "Esta inscrição Push já está vinculada."}), 409
    if not inscricao:
        inscricao = PushSubscription(
            usuario_id=usuario_id,
            endpoint=endpoint,
            endpoint_hash=endpoint_hash,
        )
        db.session.add(inscricao)

    inscricao.p256dh = keys["p256dh"]
    inscricao.auth = keys["auth"]
    db.session.commit()
    return jsonify({"mensagem": "Dispositivo inscrito para receber Push."}), 201


@notificacoes_bp.route("/push/inscricoes", methods=["DELETE"])
def remover_inscricao_push():
    usuario_id = _usuario_id()
    dados = request.get_json(silent=True) or {}
    endpoint = dados.get("endpoint")
    if not isinstance(endpoint, str) or not endpoint:
        return jsonify({"erro": "Endpoint Push é obrigatório."}), 400

    inscricao = PushSubscription.query.filter_by(
        usuario_id=usuario_id,
        endpoint_hash=hash_endpoint(endpoint),
    ).first()
    if inscricao:
        db.session.delete(inscricao)
        db.session.commit()
    return jsonify({"mensagem": "Inscrição Push removida."}), 200