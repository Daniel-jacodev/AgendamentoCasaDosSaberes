"""Comunica decisões e mudanças aos solicitantes depois que a agenda foi atualizada."""

import logging
import os
import smtplib
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from email.utils import make_msgid
from html import escape
from pathlib import Path
from ssl import create_default_context
from typing import Literal

from fastapi import BackgroundTasks

from app.constants.espacos import ESPACOS
from app.models.evento import Evento
from app.models.visita import Visita

logger = logging.getLogger(__name__)
MARCA = Path(__file__).resolve().parents[1] / 'assets' / 'marca-email.png'
CASA = 'Casa de Saberes Cego Aderaldo'

type Acao = Literal['aprovacao', 'alteracao', 'cancelamento', 'recusa']

TEXTOS = {
    'aprovacao': ('Agendamento aprovado', 'Sua solicitação foi aprovada. Confira os dados do agendamento abaixo.'),
    'alteracao': ('Agendamento atualizado', 'A equipe atualizou os dados da sua solicitação. Confira a versão atual abaixo.'),
    'cancelamento': ('Agendamento cancelado', 'Sua solicitação foi cancelada. A data e o horário abaixo são os do agendamento cancelado.'),
    'recusa': ('Solicitação não aprovada', 'Após análise da equipe, esta solicitação não foi aprovada.'),
}
ACOES_STATUS: dict[str, Acao] = {
    'aceito': 'aprovacao',
    'aprovada': 'aprovacao',
    'negado': 'recusa',
    'negada': 'recusa',
    'cancelado': 'cancelamento',
    'cancelada': 'cancelamento',
}
STATUS = {
    'pendente': 'Aguardando análise',
    'aceito': 'Aprovado',
    'aprovada': 'Aprovada',
    'negado': 'Não aprovado',
    'negada': 'Não aprovada',
    'cancelado': 'Cancelado',
    'cancelada': 'Cancelada',
}


# Copia os dados necessários ao envio para a tarefa em segundo plano usar sem a sessão do banco.
@dataclass(frozen=True)
class Notificacao:
    destinatario: str
    responsavel: str
    tipo: str
    referencia: str
    acao: Acao
    dados: tuple[tuple[str, str], ...]


def _periodo(inicio: datetime, fim: datetime) -> tuple[tuple[str, str], ...]:
    horario = f'{inicio:%H:%M} às {fim:%H:%M}' if inicio.date() == fim.date() else f'{inicio:%d/%m/%Y %H:%M} a {fim:%d/%m/%Y %H:%M}'
    return (('Data', f'{inicio:%d/%m/%Y}'), ('Horário (Fortaleza)', horario))


def agendar_evento(
    tarefas: BackgroundTasks,
    evento: Evento,
    acao: Acao | None = None,
    *,
    motivo_recusa: str | None = None,
) -> None:
    acao = acao or ACOES_STATUS.get(evento.status)
    if not acao:
        return
    if not evento.email:
        logger.warning('Evento %s sem e-mail para a notificação de %s.', evento.id, acao)
        return
    dados = [
        ('Evento', evento.titulo),
        ('Espaço', ESPACOS.get(evento.espaco_id) or 'Não informado'),
        *_periodo(evento.data_inicio, evento.data_fim),
        ('Status', 'Cancelado' if acao == 'cancelamento' else STATUS[evento.status]),
    ]
    if acao == 'recusa' and motivo_recusa:
        dados.append(('Motivo da recusa', motivo_recusa))
    if evento.data_fim_recorrencia:
        dados.append(('Última data da recorrência', evento.data_fim_recorrencia.strftime('%d/%m/%Y')))
    tarefas.add_task(enviar_email, Notificacao(
        evento.email, evento.responsavel or 'solicitante', 'Evento', f'Evento #{evento.id}', acao, tuple(dados)
    ))


def agendar_visita(tarefas: BackgroundTasks, visita: Visita, acao: Acao | None = None) -> None:
    acao = acao or ACOES_STATUS.get(visita.status)
    if not acao:
        return
    dados = [
        ('Local', CASA),
        *_periodo(visita.data_inicio, visita.data_fim),
        ('Quantidade de participantes', str(visita.quantidade_pessoas)),
        ('Status', STATUS[visita.status]),
    ]
    if visita.instituicao:
        dados.insert(0, ('Instituição', visita.instituicao))
    tarefas.add_task(enviar_email, Notificacao(
        visita.email, visita.nome_responsavel, 'Visita mediada', f'Visita #{visita.id}', acao, tuple(dados)
    ))


def _mensagem(aviso: Notificacao, remetente: str) -> EmailMessage:
    titulo, texto = TEXTOS[aviso.acao]
    saudacao = f'Olá, {aviso.responsavel}.'
    email = EmailMessage()
    email['From'] = remetente
    email['To'] = aviso.destinatario
    email['Subject'] = f'{aviso.tipo} | {titulo} | {CASA}'
    if resposta := os.getenv('SMTP_REPLY_TO'):
        email['Reply-To'] = resposta
    linhas = '\n'.join(f'{chave}: {valor}' for chave, valor in aviso.dados)
    # Oferece uma versão legível para clientes de e-mail que exibem apenas texto.
    email.set_content(f'{saudacao}\n\n{texto}\n\nReferência: {aviso.referencia}\n{linhas}\n\nEquipe da {CASA}')
    cid = make_msgid()
    try:
        imagem = MARCA.read_bytes()
    except OSError:
        logger.warning('Imagem da assinatura de e-mail indisponível.')
        imagem = None
    assinatura = (
        f'<img src="cid:{cid[1:-1]}" width="285" alt="{CASA} e Governo do Ceará" '
        'style="display:block;width:285px;max-width:100%;height:auto;margin-top:16px">'
        if imagem else ''
    )
    # Escapa os valores preenchidos pelos solicitantes antes de inseri-los no HTML.
    linhas_html = ''.join(
        f'<tr><th scope="row" style="padding:9px 12px;text-align:left;border-bottom:1px solid #e8e2c9">'
        f'{escape(chave)}</th><td style="padding:9px 12px;border-bottom:1px solid #e8e2c9">'
        f'{escape(valor).replace("\n", "<br>")}</td></tr>' for chave, valor in aviso.dados
    )
    html = f'''<!doctype html>
<html lang="pt-BR">
<body style="margin:0;padding:24px 12px;background:#faf9f5;color:#222;font-family:Arial,sans-serif">
  <div style="max-width:600px;margin:auto;background:#fff;border:1px solid #e8e2c9">
    <div style="padding:20px 24px;background:#a22d2e;color:#fff">
      <p style="margin:0 0 6px">{escape(aviso.tipo)} · {escape(aviso.referencia)}</p>
      <h1 style="margin:0;font-size:25px">{escape(titulo)}</h1>
    </div>
    <div style="padding:20px 24px;line-height:1.5">
      <p style="margin-top:0">{escape(saudacao)}</p>
      <p>{escape(texto)}</p>
      <table style="width:100%;border-collapse:collapse;background:#faf9f5">{linhas_html}</table>
      <div style="margin-top:24px;padding-top:16px;border-top:1px solid #e8e2c9">
        Equipe da <strong>{CASA}</strong>
        {assinatura}
      </div>
    </div>
  </div>
</body>
</html>'''
    email.add_alternative(html, subtype='html')
    if imagem:
        email.get_payload()[-1].add_related(imagem, maintype='image', subtype='png', cid=cid, disposition='inline')
    return email


# Uma falha de SMTP é registrada após a gravação e não desfaz a decisão da equipe.
def enviar_email(aviso: Notificacao) -> bool:
    host = os.getenv('SMTP_HOST')
    usuario = os.getenv('SMTP_USER')
    senha = os.getenv('SMTP_PASSWORD')
    remetente = os.getenv('SMTP_FROM') or usuario
    if not host or not usuario or not senha or not remetente:
        logger.warning('Configuração SMTP incompleta. Não foi possível notificar %s.', aviso.referencia)
        return False
    try:
        porta = int(os.getenv('SMTP_PORT', '587'))
        with smtplib.SMTP(host, porta, timeout=10) as servidor:
            servidor.starttls(context=create_default_context())
            servidor.login(usuario, senha)
            servidor.send_message(_mensagem(aviso, remetente))
    except (smtplib.SMTPException, OSError, ValueError):
        logger.exception('Falha no envio do e-mail de %s para %s.', aviso.acao, aviso.referencia)
        return False
    return True
