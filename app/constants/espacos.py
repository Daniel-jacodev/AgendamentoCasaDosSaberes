"""Mantém identificadores estáveis para a agenda, a documentação da API e as notificações."""

from enum import Enum

ESPACO_SALAS_LEGADO_ID = 3
# O ID 5 identifica o turno noturno nas reservas já gravadas e no frontend.
ESPACO_AREA_EXTERNA_ID = 5
ESPACO_SALA_1_ID = 6
ESPACO_SALA_2_ID = 7
ESPACO_LATERAL_ID = 9

ESPACOS = {
    1: 'Auditório',
    2: 'Quintal',
    ESPACO_SALAS_LEGADO_ID: 'Salas Expositivas',
    4: 'Varanda',
    ESPACO_AREA_EXTERNA_ID: 'Evento noturno',
    ESPACO_SALA_1_ID: 'Sala 1',
    ESPACO_SALA_2_ID: 'Sala 2',
    ESPACO_LATERAL_ID: 'Lateral',
}

CAPACIDADE_ESPACOS = {
    1: 30,  # Auditório
    2: 1000,  # Quintal
    ESPACO_SALAS_LEGADO_ID: None,
    4: 40,  # Varanda
    ESPACO_AREA_EXTERNA_ID: None,
    ESPACO_SALA_1_ID: None,
    ESPACO_SALA_2_ID: None,
    ESPACO_LATERAL_ID: 100,
}

ESPACO_ID_MINIMO = min(ESPACOS)
ESPACO_ID_MAXIMO = max(ESPACOS)

DESCRICAO_ESPACOS = '; '.join(
    f'{id_espaco} = {nome}'
    for id_espaco, nome in ESPACOS.items()
)


def espaco_existe(espaco_id: int) -> bool:
    return espaco_id in ESPACOS


def capacidade_espaco(espaco_id: int) -> int | None:
    return CAPACIDADE_ESPACOS.get(espaco_id)


def espacos_conflitantes(espaco_id: int) -> tuple[int, ...]:
    salas = (
        ESPACO_SALA_1_ID,
        ESPACO_SALA_2_ID,
    )

    if espaco_id == ESPACO_SALAS_LEGADO_ID:
        return (
            espaco_id,
            *salas,
        )

    if espaco_id in salas:
        return (
            espaco_id,
            ESPACO_SALAS_LEGADO_ID,
        )

    return (espaco_id,)


class Espaco(str, Enum):
    AUDITORIO = 'auditorio'
    QUINTAL = 'quintal'
    VARANDA = 'varanda'
    AREA_EXTERNA = 'area_externa'
    SALAS_EXPOSITIVAS = 'salas_expositivas'
    SALA_1 = 'sala_1'
    SALA_2 = 'sala_2'
    LATERAL = 'lateral'
