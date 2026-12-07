import json
import smtplib
import ssl
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from flask import current_app


class SMTPNaoConfigurado(RuntimeError):
    pass


BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def brevo_configurado():
    return bool(
        current_app.config.get("BREVO_API_KEY")
        and current_app.config.get("SMTP_FROM_EMAIL")
    )


def smtp_configurado():
    if brevo_configurado():
        return True
    return all(
        current_app.config.get(nome)
        for nome in (
            "SMTP_HOST",
            "SMTP_USERNAME",
            "SMTP_PASSWORD",
            "SMTP_FROM_EMAIL",
        )
    )


def _enviar_por_brevo(mensagem):
    def endereco(valor):
        nome, _, resto = valor.rpartition("<")
        if resto:
            item = {"email": resto.rstrip(">").strip()}
            if nome.strip():
                item["name"] = nome.strip()
            return item
        return {"email": valor.strip()}

    corpo_texto = mensagem.get_body(preferencelist=("plain",))
    corpo_html = mensagem.get_body(preferencelist=("html",))
    payload = {
        "sender": endereco(str(mensagem["From"])),
        "to": [endereco(item) for item in str(mensagem["To"]).split(",")],
        "subject": str(mensagem["Subject"]),
    }
    if mensagem["Reply-To"]:
        payload["replyTo"] = endereco(str(mensagem["Reply-To"]))
    if corpo_texto:
        payload["textContent"] = corpo_texto.get_content()
    if corpo_html:
        payload["htmlContent"] = corpo_html.get_content()

    requisicao = Request(
        BREVO_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "api-key": current_app.config["BREVO_API_KEY"],
            "content-type": "application/json",
            "accept": "application/json",
        },
    )
    try:
        with urlopen(requisicao, timeout=10):
            pass
    except HTTPError as erro:
        detalhe = erro.read().decode("utf-8", "replace")[:300]
        raise OSError(f"Brevo recusou o envio ({erro.code}): {detalhe}") from erro
    return {}


def enviar_email(mensagem):
    if not smtp_configurado():
        raise SMTPNaoConfigurado("O envio de e-mail não está configurado.")

    if brevo_configurado():
        return _enviar_por_brevo(mensagem)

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
