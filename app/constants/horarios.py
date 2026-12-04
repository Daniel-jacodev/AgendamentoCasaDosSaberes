"""Centraliza os expedientes e durações para que consulta e gravação apliquem os mesmos limites."""

from datetime import time

INICIO_EXPEDIENTE = time(8, 0)
FIM_EXPEDIENTE = time(18, 0)
FIM_EXPEDIENTE_NOTURNO = time(21, 0)

INICIO_INTERVALO = time(12, 0)
FIM_INTERVALO = time(13, 30)

DURACAO_MINIMA_HORAS = 2
DURACAO_MAXIMA_HORAS = 3

PERMITE_EVENTO_NOTURNO = True
