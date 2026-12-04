"""Registra os modelos nos metadados do SQLAlchemy para a inicialização do banco e dos testes."""

from app.models.arquivo import ArquivoPDF
from app.models.conteudo_visita import Exposicao, FormularioVisita
from app.models.evento import Evento
from app.models.visita import Visita

__all__ = ['ArquivoPDF', 'Evento', 'Exposicao', 'FormularioVisita', 'Visita']
