import re
import smtplib
import ssl
from email.message import EmailMessage

from flask import Blueprint, current_app, jsonify, request


suporte_bp = Blueprint("suporte", __name__, url_prefix="/api/suporte")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@suporte_bp.route("", methods=["POST"])
def enviar_mensagem():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        return jsonify({"erro": "Envie os dados da mensagem em JSON."}), 400

    nome = dados.get("name")
    email = dados.get("email")
    assunto = dados.get("_subject")
    mensagem = dados.get("message")

    if not all(
        isinstance(valor, str) and valor.strip()
        for valor in (nome, email, assunto, mensagem)
    ):
        return jsonify({
            "erro": "Preencha nome, e-mail, assunto e mensagem."
        }), 400

    nome = nome.strip()
    email = email.strip()
    assunto = assunto.strip()
    mensagem = mensagem.strip()

    if (
        len(nome) > 120
        or len(email) > 254
        or len(assunto) > 120
        or len(mensagem) > 5000
        or not EMAIL_PATTERN.fullmatch(email)
        or any(caractere in valor for valor in (nome, email, assunto) for caractere in "\r\n")
    ):
        return jsonify({"erro": "Confira os dados informados e tente novamente."}), 400

    if dados.get("website"):
        return jsonify({"erro": "Não foi possível validar o formulário."}), 400

    smtp_host = current_app.config.get("SMTP_HOST")
    smtp_username = current_app.config.get("SMTP_USERNAME")
    smtp_password = current_app.config.get("SMTP_PASSWORD")
    smtp_from_email = current_app.config.get("SMTP_FROM_EMAIL")
    support_email = current_app.config.get("SUPPORT_EMAIL")
    if not all((
        smtp_host,
        smtp_username,
        smtp_password,
        smtp_from_email,
        support_email,
    )):
        return jsonify({
            "erro": (
                "O envio de e-mail ainda não está configurado. "
                "Envie sua mensagem diretamente para o e-mail de suporte."
            )
        }), 503

    mensagem_email = EmailMessage()
    mensagem_email["Subject"] = f"[PETisko] {assunto}"
    mensagem_email["From"] = f"PETisko <{smtp_from_email}>"
    mensagem_email["To"] = support_email
    mensagem_email["Reply-To"] = email
    mensagem_email.set_content(
        f"Nome: {nome}\n"
        f"E-mail: {email}\n\n"
        f"Mensagem:\n{mensagem}"
    )

    smtp_port = current_app.config["SMTP_PORT"]
    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(
                smtp_host,
                smtp_port,
                timeout=10,
                context=ssl.create_default_context(),
            ) as servidor:
                servidor.login(smtp_username, smtp_password)
                destinatarios_recusados = servidor.send_message(mensagem_email)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as servidor:
                servidor.ehlo()
                servidor.starttls(context=ssl.create_default_context())
                servidor.ehlo()
                servidor.login(smtp_username, smtp_password)
                destinatarios_recusados = servidor.send_message(mensagem_email)
    except (OSError, smtplib.SMTPException):
        current_app.logger.exception("Falha ao enviar mensagem de suporte por e-mail.")
        return jsonify({
            "erro": (
                "Não foi possível enviar sua mensagem agora. "
                "Tente novamente ou use o e-mail de suporte."
            )
        }), 502

    if destinatarios_recusados:
        current_app.logger.error(
            "O servidor SMTP recusou o destinatário da mensagem de suporte."
        )
        return jsonify({
            "erro": (
                "O servidor de e-mail recusou a mensagem. "
                "Tente novamente ou use o e-mail de suporte."
            )
        }), 502

    return jsonify({
        "mensagem": "Mensagem enviada com sucesso. Em breve responderemos."
    }), 200
