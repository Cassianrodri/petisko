from datetime import datetime, timedelta
from hashlib import sha256
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import current_app
from pywebpush import WebPushException, webpush

from app.extt import db
from app.modelo.notificacao import PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO
from app.modelo.notificacao_entrega import NotificacaoEntrega
from app.modelo.push_subscription import PushSubscription


def canais_disponiveis():
    config = current_app.config
    return {
        "email": all(
            config.get(name)
            for name in (
                "SMTP_HOST",
                "SMTP_USERNAME",
                "SMTP_PASSWORD",
                "SMTP_FROM_EMAIL",
            )
        ),
        "push": bool(
            config.get("VAPID_PUBLIC_KEY")
            and config.get("VAPID_PRIVATE_KEY")
            and config.get("VAPID_SUBJECT")
        ),
        "whatsapp": bool(
            config.get("WHATSAPP_ACCESS_TOKEN")
            and config.get("WHATSAPP_PHONE_NUMBER_ID")
            and config.get("WHATSAPP_TEMPLATE_NAME")
            and config.get("WHATSAPP_TEMPLATE_LANGUAGE")
            and config.get("WHATSAPP_GRAPH_API_VERSION")
        ),
    }


def hash_endpoint(endpoint):
    return sha256(endpoint.encode("utf-8")).hexdigest()


def enviar_push(usuario_id, titulo, mensagem):
    assinaturas = PushSubscription.query.filter_by(
        usuario_id=usuario_id
    ).all()
    if not assinaturas:
        raise RuntimeError("Nenhum dispositivo está inscrito para receber Push.")

    dados = json.dumps({
        "title": titulo,
        "body": mensagem,
        "url": "/index.html",
    })
    enviadas = 0
    falhas = []
    for assinatura in assinaturas:
        try:
            webpush(
                subscription_info={
                    "endpoint": assinatura.endpoint,
                    "keys": {
                        "p256dh": assinatura.p256dh,
                        "auth": assinatura.auth,
                    },
                },
                data=dados,
                vapid_private_key=current_app.config["VAPID_PRIVATE_KEY"],
                vapid_claims={
                    "sub": current_app.config["VAPID_SUBJECT"],
                },
                timeout=10,
                ttl=3600,
            )
            enviadas += 1
        except WebPushException as error:
            status = getattr(error.response, "status_code", None)
            if status in {404, 410}:
                db.session.delete(assinatura)
                db.session.commit()
            else:
                falhas.append(error)

    if falhas:
        raise RuntimeError(
            f"Falha ao enviar Push para {len(falhas)} dispositivo(s)."
        ) from falhas[0]
    if not enviadas:
        raise RuntimeError("As inscrições Push expiraram; ative Push novamente.")


def _telefone_whatsapp(telefone):
    digitos = re.sub(r"\D", "", telefone or "")
    if len(digitos) in {10, 11}:
        return f"55{digitos}"
    if len(digitos) in {12, 13} and digitos.startswith("55"):
        return digitos
    raise RuntimeError("Cadastre um telefone brasileiro válido para o WhatsApp.")


def enviar_whatsapp(telefone, titulo, mensagem):
    config = current_app.config
    numero = _telefone_whatsapp(telefone)
    template = {
        "name": config["WHATSAPP_TEMPLATE_NAME"],
        "language": {"code": config["WHATSAPP_TEMPLATE_LANGUAGE"]},
        "components": [{
            "type": "body",
            "parameters": [
                {"type": "text", "text": titulo[:150]},
                {"type": "text", "text": mensagem[:1000]},
            ],
        }],
    }
    payload = json.dumps({
        "messaging_product": "whatsapp",
        "to": numero,
        "type": "template",
        "template": template,
    }).encode("utf-8")
    url = (
        "https://graph.facebook.com/"
        f"{config['WHATSAPP_GRAPH_API_VERSION']}/"
        f"{config['WHATSAPP_PHONE_NUMBER_ID']}/messages"
    )
    request = Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {config['WHATSAPP_ACCESS_TOKEN']}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            response.read()
    except HTTPError as error:
        detalhe = error.read(500).decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Meta WhatsApp API retornou HTTP {error.code}: {detalhe}"
        ) from error
    except URLError as error:
        raise RuntimeError(
            f"Não foi possível conectar à Meta WhatsApp API: {error.reason}"
        ) from error


def _enviar_canal(notificacao, usuario, canal, evento, titulo, mensagem):
    if canal == "push" and not usuario.pref_push:
        return
    if canal == "whatsapp" and not usuario.pref_whatsapp:
        return

    entrega = NotificacaoEntrega.query.filter_by(
        notificacao_id=notificacao.id,
        canal=canal,
        evento=evento,
    ).first()
    agora = datetime.utcnow()
    if entrega and entrega.enviado_em:
        return
    if (
        entrega
        and entrega.tentado_em
        and entrega.tentado_em > agora - timedelta(hours=1)
    ):
        return
    if not entrega:
        entrega = NotificacaoEntrega(
            notificacao_id=notificacao.id,
            canal=canal,
            evento=evento,
        )
        db.session.add(entrega)

    entrega.tentado_em = agora
    entrega.erro = None
    db.session.commit()

    try:
        if canal == "push":
            enviar_push(usuario.id, titulo, mensagem)
        else:
            enviar_whatsapp(usuario.telefone, titulo, mensagem)
    except (OSError, RuntimeError) as error:
        entrega.erro = str(error)[:500]
        db.session.commit()
        current_app.logger.error(
            "Falha na entrega da notificação %s pelo canal %s: %s",
            notificacao.id,
            canal,
            error,
        )
        return

    entrega.enviado_em = datetime.utcnow()
    db.session.commit()


def enviar_canais_notificacao(notificacao, evento="confirmacao"):
    from app.modelo.usuario import Usuario

    usuario = db.session.get(Usuario, notificacao.usuario_id)
    if not usuario:
        current_app.logger.error(
            "Não foi possível entregar notificação %s: usuário inexistente.",
            notificacao.id,
        )
        return

    if evento == "lembrete":
        titulo = f"Lembrete: {notificacao.titulo}"
        mensagem = (
            notificacao.mensagem
            if (notificacao.origem or "").startswith(
                PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO
            )
            else f"Amanhã: {notificacao.mensagem}"
        )
    else:
        titulo = notificacao.titulo
        mensagem = notificacao.mensagem

    canais = canais_disponiveis()
    for canal, preferencia in (
        ("push", usuario.pref_push),
        ("whatsapp", usuario.pref_whatsapp),
    ):
        if not preferencia:
            continue
        if not canais[canal]:
            current_app.logger.error(
                "Canal %s ativado, mas não configurado para notificação %s.",
                canal,
                notificacao.id,
            )
            continue
        _enviar_canal(notificacao, usuario, canal, evento, titulo, mensagem)
