import smtplib
import ssl

from flask import current_app


class SMTPNaoConfigurado(RuntimeError):
    pass


def smtp_configurado():
    return all(
        current_app.config.get(nome)
        for nome in (
            "SMTP_HOST",
            "SMTP_USERNAME",
            "SMTP_PASSWORD",
            "SMTP_FROM_EMAIL",
        )
    )


def enviar_email(mensagem):
    if not smtp_configurado():
        raise SMTPNaoConfigurado("O envio de e-mail não está configurado.")

    host = current_app.config["SMTP_HOST"]
    porta = current_app.config["SMTP_PORT"]
    usuario = current_app.config["SMTP_USERNAME"]
    senha = current_app.config["SMTP_PASSWORD"]

    if porta == 465:
        with smtplib.SMTP_SSL(
            host,
            porta,
            timeout=10,
            context=ssl.create_default_context(),
        ) as servidor:
            servidor.login(usuario, senha)
            return servidor.send_message(mensagem)

    with smtplib.SMTP(host, porta, timeout=10) as servidor:
        servidor.ehlo()
        servidor.starttls(context=ssl.create_default_context())
        servidor.ehlo()
        servidor.login(usuario, senha)
        return servidor.send_message(mensagem)
