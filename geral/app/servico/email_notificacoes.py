import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


def enviar_email_notificacao(destinatario, assunto, conteudo):
    configuracao = {
        "host": current_app.config.get("SMTP_HOST"),
        "usuario": current_app.config.get("SMTP_USERNAME"),
        "senha": current_app.config.get("SMTP_PASSWORD"),
        "remetente": current_app.config.get("SMTP_FROM_EMAIL"),
    }
    if not all(configuracao.values()):
        raise RuntimeError(
            "O envio de e-mail não está configurado. Configure SMTP_HOST, "
            "SMTP_USERNAME, SMTP_PASSWORD e SMTP_FROM_EMAIL."
        )

    mensagem = EmailMessage()
    mensagem["Subject"] = f"[PETisko] {assunto}"
    mensagem["From"] = f"PETisko <{configuracao['remetente']}>"
    mensagem["To"] = destinatario
    mensagem.set_content(conteudo)

    porta = current_app.config["SMTP_PORT"]
    if porta == 465:
        servidor_cls = smtplib.SMTP_SSL
        opcoes = {"context": ssl.create_default_context()}
    else:
        servidor_cls = smtplib.SMTP
        opcoes = {}

    with servidor_cls(
        configuracao["host"],
        porta,
        timeout=10,
        **opcoes,
    ) as servidor:
        if porta != 465:
            servidor.ehlo()
            servidor.starttls(context=ssl.create_default_context())
            servidor.ehlo()
        servidor.login(configuracao["usuario"], configuracao["senha"])
        recusados = servidor.send_message(mensagem)

    if recusados:
        raise smtplib.SMTPRecipientsRefused(recusados)
