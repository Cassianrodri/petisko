from datetime import datetime, timedelta
import smtplib

from flask import current_app
from sqlalchemy import or_

from app.extt import db
from app.modelo.notificacao import (
    Notificacao,
    PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO,
)
from app.modelo.notificacao_entrega import NotificacaoEntrega
from app.modelo.usuario import Usuario
from app.servico.email_notificacoes import enviar_email_notificacao
from app.servico.notificacoes_canais import enviar_canais_notificacao


def registrar_agendamento(
    *,
    usuario_id,
    pet_id,
    pet_nome,
    tipo,
    origem,
    titulo,
    evento_em,
    descricao,
):
    agora = datetime.utcnow()
    notificacao = Notificacao.query.filter_by(origem=origem).first()
    if evento_em <= agora:
        if notificacao:
            notificacao.evento_em = evento_em
            notificacao.data_lembrete = None
        return None

    data_lembrete = evento_em - timedelta(days=1)
    if data_lembrete <= agora:
        data_lembrete = None

    mensagem = (
        f"Agendamento: {descricao} para {pet_nome}. "
        f"Data e hora: {evento_em.strftime('%d/%m/%Y às %H:%M')}."
    )
    if notificacao is None:
        notificacao = Notificacao(
            usuario_id=usuario_id,
            pet_id=pet_id,
            tipo=tipo,
            origem=origem,
            criado_em=agora,
        )
        db.session.add(notificacao)

    if (
        notificacao.id is not None
        and notificacao.evento_em == evento_em
        and notificacao.titulo is not None
        and notificacao.mensagem is not None
        and notificacao.titulo.removeprefix("Lembrete: ") == titulo
        and notificacao.mensagem.removeprefix("Amanhã: ") == mensagem
    ):
        return notificacao

    if notificacao.id is not None:
        NotificacaoEntrega.query.filter_by(
            notificacao_id=notificacao.id
        ).delete(synchronize_session=False)

    notificacao.titulo = titulo
    notificacao.mensagem = mensagem
    notificacao.evento_em = evento_em
    notificacao.data_lembrete = data_lembrete
    notificacao.lida = False
    notificacao.email_confirmacao_enviado_em = None
    notificacao.email_confirmacao_tentado_em = None
    notificacao.email_lembrete_enviado_em = None
    notificacao.email_lembrete_tentado_em = None
    return notificacao


def cancelar_agendamento(origem):
    notificacao = Notificacao.query.filter_by(origem=origem).first()
    if not notificacao:
        return
    notificacao.titulo = "Agendamento cancelado"
    notificacao.mensagem = "Este agendamento foi cancelado ou removido."
    notificacao.evento_em = None
    notificacao.data_lembrete = None
    notificacao.email_confirmacao_enviado_em = None
    notificacao.email_confirmacao_tentado_em = datetime.utcnow()
    notificacao.email_lembrete_enviado_em = None
    notificacao.email_lembrete_tentado_em = None


def enviar_confirmacao(notificacao):
    if not notificacao or notificacao.email_confirmacao_enviado_em:
        if notificacao:
            enviar_canais_notificacao(notificacao, "confirmacao")
        return True

    agora = datetime.utcnow()
    notificacao.email_confirmacao_tentado_em = agora
    db.session.commit()

    usuario = db.session.get(Usuario, notificacao.usuario_id)
    if not usuario:
        current_app.logger.error(
            "Não foi possível enviar notificação %s: usuário inexistente.",
            notificacao.id,
        )
        return False

    if not usuario.pref_email:
        enviar_canais_notificacao(notificacao, "confirmacao")
        return True

    if notificacao.data_lembrete and (
        notificacao.origem or ""
    ).startswith(PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO):
        lembrete = "\n\nVocê receberá este lembrete na data e horário escolhidos."
    else:
        lembrete = (
            "\n\nVocê receberá um lembrete por e-mail um dia antes."
            if notificacao.data_lembrete
            else ""
        )
    try:
        enviar_email_notificacao(
            usuario.email,
            notificacao.titulo,
            notificacao.mensagem + lembrete,
        )
    except (OSError, RuntimeError, smtplib.SMTPException):
        current_app.logger.exception(
            "Falha ao enviar confirmação de agendamento para notificação %s.",
            notificacao.id,
        )
        enviar_canais_notificacao(notificacao, "confirmacao")
        return False

    notificacao.email_confirmacao_enviado_em = datetime.utcnow()
    db.session.commit()
    enviar_canais_notificacao(notificacao, "confirmacao")
    return True


def processar_lembretes_agendados(agora=None):
    agora = agora or datetime.utcnow()
    tentativas_pendentes = Notificacao.query.filter(
        Notificacao.origem.isnot(None),
        Notificacao.email_confirmacao_enviado_em.is_(None),
        or_(
            Notificacao.email_confirmacao_tentado_em.is_(None),
            Notificacao.email_confirmacao_tentado_em <= agora - timedelta(days=1),
        ),
        Notificacao.evento_em > agora,
    ).all()
    for notificacao in tentativas_pendentes:
        enviar_confirmacao(notificacao)

    agendamentos_ativos = Notificacao.query.filter(
        Notificacao.origem.isnot(None),
        Notificacao.evento_em > agora,
    ).all()
    for notificacao in agendamentos_ativos:
        enviar_canais_notificacao(notificacao, "confirmacao")
        if notificacao.data_lembrete and notificacao.data_lembrete <= agora:
            enviar_canais_notificacao(notificacao, "lembrete")

    lembretes = Notificacao.query.filter(
        Notificacao.origem.isnot(None),
        Notificacao.data_lembrete.isnot(None),
        Notificacao.data_lembrete <= agora,
        Notificacao.evento_em > agora,
        Notificacao.email_lembrete_enviado_em.is_(None),
        or_(
            Notificacao.email_lembrete_tentado_em.is_(None),
            Notificacao.email_lembrete_tentado_em
            <= agora - timedelta(days=1),
        ),
    ).all()
    for notificacao in lembretes:
        usuario = db.session.get(Usuario, notificacao.usuario_id)
        if not usuario:
            current_app.logger.error(
                "Não foi possível enviar lembrete %s: usuário inexistente.",
                notificacao.id,
            )
            continue
        notificacao.email_lembrete_tentado_em = agora
        db.session.commit()
        if not usuario.pref_email:
            continue
        try:
            enviar_email_notificacao(
                usuario.email,
                f"Lembrete: {notificacao.titulo}",
                f"Amanhã: {notificacao.mensagem}",
            )
        except (OSError, RuntimeError, smtplib.SMTPException):
            current_app.logger.exception(
                "Falha ao enviar lembrete de agendamento %s.",
                notificacao.id,
            )
            continue

        notificacao.titulo = f"Lembrete: {notificacao.titulo}"
        notificacao.mensagem = f"Amanhã: {notificacao.mensagem}"
        notificacao.lida = False
        notificacao.email_lembrete_enviado_em = agora
        db.session.commit()

    lembretes_personalizados = Notificacao.query.filter(
        Notificacao.origem.like(
            f"{PREFIXO_ORIGEM_LEMBRETE_PERSONALIZADO}%"
        ),
        Notificacao.data_lembrete.isnot(None),
        Notificacao.data_lembrete <= agora,
    ).all()
    for notificacao in lembretes_personalizados:
        usuario = db.session.get(Usuario, notificacao.usuario_id)
        if not usuario:
            current_app.logger.error(
                "Não foi possível enviar lembrete personalizado %s: "
                "usuário inexistente.",
                notificacao.id,
            )
            continue

        primeiro_envio = notificacao.email_lembrete_tentado_em is None
        if primeiro_envio:
            notificacao.lida = False

        if not usuario.pref_email:
            notificacao.email_lembrete_tentado_em = agora
            notificacao.email_lembrete_enviado_em = agora
            notificacao.data_lembrete = None
            db.session.commit()
            enviar_canais_notificacao(notificacao, "lembrete")
            continue

        if notificacao.email_lembrete_enviado_em:
            notificacao.data_lembrete = None
            db.session.commit()
            enviar_canais_notificacao(notificacao, "lembrete")
            continue

        if (
            notificacao.email_lembrete_tentado_em
            and notificacao.email_lembrete_tentado_em
            > agora - timedelta(days=1)
        ):
            enviar_canais_notificacao(notificacao, "lembrete")
            continue

        notificacao.email_lembrete_tentado_em = agora
        db.session.commit()
        try:
            enviar_email_notificacao(
                usuario.email,
                f"Lembrete: {notificacao.titulo}",
                notificacao.mensagem,
            )
        except (OSError, RuntimeError, smtplib.SMTPException):
            current_app.logger.exception(
                "Falha ao enviar lembrete personalizado %s.",
                notificacao.id,
            )
            enviar_canais_notificacao(notificacao, "lembrete")
            continue

        notificacao.email_lembrete_enviado_em = agora
        notificacao.data_lembrete = None
        db.session.commit()
        enviar_canais_notificacao(notificacao, "lembrete")

    return (
        len(tentativas_pendentes),
        len(lembretes) + len(lembretes_personalizados),
    )
