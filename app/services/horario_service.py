"""Mantém as datas civis no fuso da Casa, independentemente do fuso do servidor ou do navegador."""

from datetime import datetime
from zoneinfo import ZoneInfo

FUSO_DA_CASA = ZoneInfo('America/Fortaleza')


def horario_local(valor: datetime) -> datetime:
    # Datas sem offset já seguem o horário de Fortaleza usado pela agenda e pelo banco.
    if valor.tzinfo is None:
        return valor
    return valor.astimezone(FUSO_DA_CASA).replace(tzinfo=None)


def agora_local() -> datetime:
    return datetime.now(FUSO_DA_CASA).replace(tzinfo=None)
