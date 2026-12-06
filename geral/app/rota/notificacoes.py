from datetime import datetime
from urllib.parse import urlsplit
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extt import db
from app.modelo.notificacao import (
    Notificacao,
    PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO,
)
from app.modelo.notificacao_entrega import NotificacaoEntrega
from app.modelo.pet import Pet
from app.modelo.push_subscription import PushSubscription
from app.servico.notificacoes_agendadas import enviar_confirmacao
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


def _serializar_lembrete(notificacao):
    pet = (
        db.session.get(Pet, notificacao.pet_id)
        if notificacao.pet_id is not None
        else None
    )
    return {
        "id": notificacao.id,
        "titulo": notificacao.titulo,
        "mensagem": notificacao.mensagem,
        "pet_id": notificacao.pet_id,
        "pet_nome": pet.nome if pet else None,
        "evento_em": (
            notificacao.evento_em.isoformat(sep=" ")
            if notificacao.evento_em
            else None
        ),
        "lembrete_enviado": notificacao.data_lembrete is None,
        "lida": notificacao.lida,
    }


def _validar_dados_lembrete(dados, usuario_id):
    if not isinstance(dados, dict):
        return None, (jsonify({"erro": "Envie os dados do lembrete."}), 400)

    titulo = dados.get("titulo")
    if not isinstance(titulo, str) or not titulo.strip():
        return None, (jsonify({"erro": "O título do lembrete é obrigatório."}), 400)
    titulo = titulo.strip()
    if len(titulo) > 150:
        return None, (jsonify({"erro": "O título deve ter no máximo 150 caracteres."}), 400)

    mensagem = dados.get("mensagem", "")
    if not isinstance(mensagem, str):
        return None, (jsonify({"erro": "A descrição do lembrete é inválida."}), 400)
    mensagem = mensagem.strip()
    if len(mensagem) > 2000:
        return None, (
            jsonify({"erro": "A descrição deve ter no máximo 2000 caracteres."}),
            400,
        )

    evento_em = dados.get("evento_em")
    if not isinstance(evento_em, str):
        return None, (
            jsonify({"erro": "Informe a data e o horário do lembrete."}),
            400,
        )
    try:
        evento_em = datetime.fromisoformat(evento_em)
    except ValueError:
        return None, (
            jsonify({"erro": "A data e o horário do lembrete são inválidos."}),
            400,
        )
    if evento_em.tzinfo is not None:
        evento_em = evento_em.replace(tzinfo=None)
    if evento_em <= datetime.utcnow():
        return None, (
            jsonify({"erro": "Escolha uma data e horário futuros."}),
            400,
        )

    pet_id = dados.get("pet_id")
    if pet_id in (None, ""):
        pet_id = None
    elif (
        not isinstance(pet_id, int)
        or isinstance(pet_id, bool)
        or pet_id <= 0
    ):
        return None, (jsonify({"erro": "O pet selecionado é inválido."}), 400)
    elif not Pet.query.filter_by(
        id=pet_id,
        usuario_id=usuario_id,
    ).first():
        return None, (jsonify({"erro": "Pet não encontrado."}), 404)

    if not mensagem:
        mensagem = (
            f"{titulo} em {evento_em.strftime('%d/%m/%Y às %H:%M')}."
        )
    return {
        "titulo": titulo,
        "mensagem": mensagem,
        "pet_id": pet_id,
        "evento_em": evento_em,
    }, None


def _lembrete_do_usuario(lembrete_id, usuario_id):
    return Notificacao.query.filter_by(
        id=lembrete_id,
        usuario_id=usuario_id,
    ).filter(
        Notificacao.origem.like(
            f"{PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO}%"
        )
    ).first()


def _resposta_com_aviso_email(notificacao, email_enviado, mensagem):
    resposta = {
        "mensagem": mensagem,
        "lembrete": _serializar_lembrete(notificacao),
    }
    if not email_enviado:
        resposta["aviso_email"] = (
            "O lembrete foi salvo, mas não foi possível enviar o e-mail "
            "de confirmação."
        )
    return resposta


@notificacoes_bp.route("/lembretes", methods=["GET"])
def listar_lembretes_personalizados():
    usuario_id = _usuario_id()
    lembretes = Notificacao.query.filter_by(
        usuario_id=usuario_id,
    ).filter(
        Notificacao.origem.like(
            f"{PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO}%"
        )
    ).order_by(
        Notificacao.evento_em.asc(),
        Notificacao.id.asc(),
    ).all()
    return jsonify([
        _serializar_lembrete(lembrete)
        for lembrete in lembretes
    ]), 200


@notificacoes_bp.route("/lembretes", methods=["POST"])
def criar_lembrete_personalizado():
    usuario_id = _usuario_id()
    dados, erro = _validar_dados_lembrete(
        request.get_json(silent=True),
        usuario_id,
    )
    if erro:
        return erro

    agora = datetime.utcnow()
    notificacao = Notificacao(
        usuario_id=usuario_id,
        pet_id=dados["pet_id"],
        titulo=dados["titulo"],
        mensagem=dados["mensagem"],
        tipo="outro",
        evento_em=dados["evento_em"],
        data_lembrete=dados["evento_em"],
        origem=f"{PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO}{uuid4().hex}",
        lida=False,
        criado_em=agora,
    )
    db.session.add(notificacao)
    db.session.commit()
    email_enviado = enviar_confirmacao(notificacao)
    return jsonify(_resposta_com_aviso_email(
        notificacao,
        email_enviado,
        "Lembrete criado com sucesso.",
    )), 201


@notificacoes_bp.route("/lembretes/<int:lembrete_id>", methods=["PUT"])
def editar_lembrete_personalizado(lembrete_id):
    usuario_id = _usuario_id()
    notificacao = _lembrete_do_usuario(lembrete_id, usuario_id)
    if not notificacao:
        return jsonify({"erro": "Lembrete não encontrado."}), 404

    dados, erro = _validar_dados_lembrete(
        request.get_json(silent=True),
        usuario_id,
    )
    if erro:
        return erro

    NotificacaoEntrega.query.filter_by(
        notificacao_id=notificacao.id,
    ).delete(synchronize_session=False)
    notificacao.pet_id = dados["pet_id"]
    notificacao.titulo = dados["titulo"]
    notificacao.mensagem = dados["mensagem"]
    notificacao.evento_em = dados["evento_em"]
    notificacao.data_lembrete = dados["evento_em"]
    notificacao.lida = False
    notificacao.email_confirmacao_enviado_em = None
    notificacao.email_confirmacao_tentado_em = None
    notificacao.email_lembrete_enviado_em = None
    notificacao.email_lembrete_tentado_em = None
    db.session.commit()

    email_enviado = enviar_confirmacao(notificacao)
    return jsonify(_resposta_com_aviso_email(
        notificacao,
        email_enviado,
        "Lembrete atualizado com sucesso.",
    )), 200


@notificacoes_bp.route(
    "/lembretes/<int:lembrete_id>",
    methods=["DELETE"],
)
def excluir_lembrete_personalizado(lembrete_id):
    usuario_id = _usuario_id()
    notificacao = _lembrete_do_usuario(lembrete_id, usuario_id)
    if not notificacao:
        return jsonify({"erro": "Lembrete não encontrado."}), 404

    NotificacaoEntrega.query.filter_by(
        notificacao_id=notificacao.id,
    ).delete(synchronize_session=False)
    db.session.delete(notificacao)
    db.session.commit()
    return jsonify({"mensagem": "Lembrete excluído com sucesso."}), 200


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