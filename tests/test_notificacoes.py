from http import HTTPStatus
from unittest.mock import MagicMock

import pytest

from app.services import email


@pytest.fixture
def caixa(monkeypatch):
    mensagens = []
    for nome, valor in {
        'SMTP_HOST': 'smtp.example.test', 'SMTP_PORT': '587', 'SMTP_USER': 'casa@example.com',
        'SMTP_PASSWORD': 'teste', 'SMTP_FROM': 'casa@example.com',
    }.items():
        monkeypatch.setenv(nome, valor)
    smtp = MagicMock()
    smtp.return_value.__enter__.return_value.send_message.side_effect = mensagens.append
    monkeypatch.setattr(email.smtplib, 'SMTP', smtp)
    return mensagens


def _assunto(mensagem):
    return mensagem['Subject'].split(' | ')[1]


def test_notifica_aprovacao_edicao_e_cancelamento_de_evento(client, authenticated_headers, caixa):
    dados = {
        'titulo': 'Oficina <de arte>', 'descricao': 'Atividade aberta à comunidade.', 'espaco_id': 9,
        'email': 'responsavel@example.com', 'responsavel': 'Equipe cultural',
        'data_inicio': '2026-12-01T14:00:00', 'data_fim': '2026-12-01T16:00:00',
    }
    criado = client.post('/eventos/', json=dados)
    assert criado.status_code == HTTPStatus.CREATED
    assert caixa == []
    rota = f'/eventos/{criado.json()["id"]}'
    for _ in range(2):
        assert client.patch(f'{rota}/status', json={'status': 'aceito'}, headers=authenticated_headers).status_code == 200
    assert len(caixa) == 1

    alterados = {**dados, 'status': 'aceito', 'titulo': 'Oficina atualizada'}
    del alterados['email']
    alterado = client.put(rota, json=alterados, headers=authenticated_headers)
    assert alterado.status_code == 200
    assert alterado.json()['email'] == dados['email']
    assert client.patch(f'{rota}/status', json={'status': 'cancelado'}, headers=authenticated_headers).status_code == 200
    assert client.delete(rota, headers=authenticated_headers).status_code == 204
    assert [_assunto(msg) for msg in caixa] == ['Agendamento aprovado', 'Agendamento atualizado', 'Agendamento cancelado']
    assert all(msg['To'] == dados['email'] for msg in caixa)

    aprovado = caixa[0]
    texto = aprovado.get_body(preferencelist=('plain',)).get_content()
    html = aprovado.get_body(preferencelist=('html',)).get_content()
    imagem = next(parte for parte in aprovado.walk() if parte.get_content_type() == 'image/png')
    assert 'Lateral' in texto and '14:00 às 16:00' in texto
    assert 'Oficina &lt;de arte&gt;' in html
    assert f'cid:{imagem["Content-ID"][1:-1]}' in html
    assert imagem.get_payload(decode=True).startswith(b'\x89PNG\r\n\x1a\n')
    assert 'Oficina atualizada' in caixa[1].get_body(preferencelist=('plain',)).get_content()


@pytest.mark.parametrize('metodo', ['PATCH', 'PUT'])
def test_recusa_de_evento_exige_motivo_e_notifica_solicitante(client, authenticated_headers, caixa, metodo):
    dados = {
        'titulo': 'Oficina cultural', 'descricao': 'Atividade aberta à comunidade.', 'espaco_id': 9,
        'email': 'responsavel@example.com', 'responsavel': 'Equipe cultural',
        'data_inicio': '2026-12-01T14:00:00', 'data_fim': '2026-12-01T16:00:00',
    }
    criado = client.post('/eventos/', json=dados)
    assert criado.status_code == HTTPStatus.CREATED
    rota = f'/eventos/{criado.json()["id"]}'
    payload = {'status': 'negado'}
    if metodo == 'PATCH':
        rota += '/status'
    else:
        payload.update(dados)

    for invalido in [{}, {'motivo_recusa': '   '}, {'motivo_recusa': 'x' * 1001}]:
        resposta = client.request(metodo, rota, json=payload | invalido, headers=authenticated_headers)
        assert resposta.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert caixa == []

    motivo = 'A proposta <não se enquadra> na programação.\nA equipe pode receber uma nova versão.'
    for _ in range(2):
        resposta = client.request(metodo, rota, json=payload | {'motivo_recusa': f'  {motivo}  '}, headers=authenticated_headers)
        assert resposta.status_code == HTTPStatus.OK
        assert resposta.json()['status'] == 'negado'

    (mensagem,) = caixa
    assert _assunto(mensagem) == 'Solicitação não aprovada'
    assert mensagem['To'] == dados['email']
    assert f'Motivo da recusa: {motivo}' in mensagem.get_body(preferencelist=('plain',)).get_content()
    html = mensagem.get_body(preferencelist=('html',)).get_content()
    assert 'Motivo da recusa' in html
    assert '&lt;não se enquadra&gt; na programação.<br>A equipe' in html


def test_notifica_evento_criado_aprovado_e_exclusao_de_agendamento_ativo(client, authenticated_headers, caixa):
    criado = client.post('/eventos/', headers=authenticated_headers, json={
        'titulo': 'Oficina cultural', 'descricao': 'Atividade aberta à comunidade.', 'espaco_id': 9,
        'email': 'responsavel@example.com',
        'data_inicio': '2026-12-01T14:00:00', 'data_fim': '2026-12-01T16:00:00',
    })
    assert criado.status_code == HTTPStatus.CREATED
    assert client.delete(f'/eventos/{criado.json()["id"]}', headers=authenticated_headers).status_code == 204
    assert [_assunto(msg) for msg in caixa] == ['Agendamento aprovado', 'Agendamento cancelado']


def test_notifica_aprovacao_reagendamento_e_cancelamento_de_visita(client, administrador, caixa):
    criada = client.post('/visitas/', json={
        'nome_responsavel': 'Maria Souza', 'email': 'maria@example.com', 'telefone': '85999999999',
        'instituicao': 'Escola', 'quantidade_pessoas': 20,
        'data_inicio': '2026-12-01T14:00:00', 'data_fim': '2026-12-01T15:00:00',
    })
    assert criada.status_code == HTTPStatus.CREATED
    assert caixa == []
    rota = f'/visitas/{criada.json()["id"]}'
    assert client.patch(f'{rota}/status', json={'status': 'aprovada'}, headers=administrador).status_code == 200

    confirmado = {'data_inicio': '2026-12-02T10:00:00', 'data_fim': '2026-12-02T11:00:00'}
    assert client.patch(f'{rota}/horario', json=confirmado).status_code == 401
    invalido = {**confirmado, 'data_fim': '2026-12-02T12:00:00'}
    assert client.patch(f'{rota}/horario', json=invalido, headers=administrador).status_code == 422
    assert len(caixa) == 1
    for _ in range(2):
        resposta = client.patch(f'{rota}/horario', json=confirmado, headers=administrador)
        assert resposta.status_code == 200
        assert resposta.json()['data_inicio'] == confirmado['data_inicio']

    assert client.delete(rota, headers=administrador).status_code == 204
    assert [_assunto(msg) for msg in caixa] == ['Agendamento aprovado', 'Agendamento atualizado', 'Agendamento cancelado']
    texto = caixa[1].get_body(preferencelist=('plain',)).get_content()
    assert '02/12/2026' in texto and '10:00 às 11:00' in texto and 'Escola' in texto
