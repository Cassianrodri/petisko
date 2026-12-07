import smtplib
from email.message import EmailMessage

from flask import current_app

from app.servico.email import enviar_email, smtp_configurado


def enviar_email_notificacao(destinatario, assunto, conteudo):
    if not smtp_configurado():
        raise RuntimeError(
            "O envio de e-mail não está configurado. Configure BREVO_API_KEY "
            "e SMTP_FROM_EMAIL (ou SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD "
            "e SMTP_FROM_EMAIL)."
        )

    mensagem = EmailMessage()
    mensagem["Subject"] = f"[PETisko] {assunto}"
    mensagem["From"] = f"PETisko <{current_app.config['SMTP_FROM_EMAIL']}>"
    mensagem["To"] = destinatario
    mensagem.set_content(conteudo)

    recusados = enviar_email(mensagem)
    if recusados:
        raise smtplib.SMTPRecipientsRefused(recusados)
