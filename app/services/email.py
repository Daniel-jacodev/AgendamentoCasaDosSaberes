import logging
import os
import smtplib
from email.message import EmailMessage

from app.models.evento import Evento


logger = logging.getLogger(__name__)


async def _enviar_email(
    destinatario: str,
    assunto: str,
    mensagem: str,
) -> bool:
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", smtp_user)

    if not smtp_host or not smtp_user or not smtp_password or not smtp_from:
        logger.warning("Configuração SMTP incompleta.")
        return False

    email = EmailMessage()
    email["From"] = smtp_from
    email["To"] = destinatario
    email["Subject"] = assunto
    email.set_content(mensagem)

    try:
        with smtplib.SMTP(
            smtp_host,
            smtp_port,
            timeout=10,
        ) as servidor:
            servidor.starttls()
            servidor.login(
                smtp_user,
                smtp_password,
            )
            servidor.send_message(email)

        return True

    except (smtplib.SMTPException, OSError):
        logger.exception(
            "Não foi possível enviar o e-mail para %s.",
            destinatario,
        )
        return False


def _nome_solicitante(evento: Evento) -> str:
    return evento.responsavel or "solicitante"


def enviar_evento_aprovado(evento: Evento) -> bool:
    if not evento.email:
        return False

    mensagem = (
        f"Olá, {_nome_solicitante(evento)}.\n\n"
        "Sua solicitação de evento foi aprovada.\n\n"
        f"Evento: {evento.titulo}\n"
        f"Início: {evento.data_inicio}\n"
        f"Fim: {evento.data_fim}\n\n"
        "Atenciosamente,\n"
        "Casa de Saberes Cego Aderaldo, em caso de dúvidas entre com contato (85)99999-9999"
    )

    return _enviar_email(
        evento.email,
        "Solicitação de evento aprovada",
        mensagem,
    )


def enviar_evento_negado(evento: Evento) -> bool:
    if not evento.email:
        return False

    mensagem = (
        f"Olá, {_nome_solicitante(evento)}.\n\n"
        "Sua solicitação de evento não foi aprovada.\n\n"
        f"Evento: {evento.titulo}\n\n"
        "Atenciosamente,\n"
        "Casa de Saberes Cego Aderaldo, em caso de dúvidas entre com contato (85)99999-9999"
    )

    return _enviar_email(
        evento.email,
        "Atualização da solicitação de evento",
        mensagem,
    )


def enviar_evento_cancelado(evento: Evento) -> bool:
    if not evento.email:
        return False

    mensagem = (
        f"Olá, {_nome_solicitante(evento)}.\n\n"
        "Seu evento foi cancelado.\n\n"
        f"Evento: {evento.titulo}\n"
        f"Início: {evento.data_inicio}\n"
        f"Fim: {evento.data_fim}\n\n"
        "Atenciosamente,\n"
        "Casa de Saberes Cego Aderaldo, em caso de dúvidas entre com contato (85)99999-9999"
    )

    return _enviar_email(
        evento.email,
        "Evento cancelado",
        mensagem,
    )


def enviar_evento_alterado(evento: Evento) -> bool:
    if not evento.email:
        return False

    mensagem = (
        f"Olá, {_nome_solicitante(evento)}.\n\n"
        "Os dados da sua solicitação foram atualizados pela equipe administrativa.\n\n"
        f"Evento: {evento.titulo}\n"
        f"Início: {evento.data_inicio}\n"
        f"Fim: {evento.data_fim}\n"
        f"Espaço: {evento.espaco_id}\n\n"
        "Atenciosamente,\n"
        "Casa de Saberes Cego Aderaldo, em caso de dúvidas entre com contato (85)99999-9999"
    )

    return _enviar_email(
        evento.email,
        "Solicitação de evento atualizada",
        mensagem,
    )


def enviar_atualizacao_status(evento: Evento) -> bool:
    if evento.status == "aceito":
        return enviar_evento_aprovado(evento)

    if evento.status == "negado":
        return enviar_evento_negado(evento)

    if evento.status == "cancelado":
        return enviar_evento_cancelado(evento)

    return False