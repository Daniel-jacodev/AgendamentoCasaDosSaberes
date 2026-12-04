"""Reúne as rotas da agenda de mediação e do editor de perguntas usado no atendimento aos grupos."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.visita import StatusVisitaEnum
from app.schemas.conteudo_visita import FormularioVisitaSchema
from app.schemas.disponibilidade import DisponibilidadeVisitaResponse
from app.schemas.visita import (
    VisitaCreate,
    VisitaHorarioUpdate,
    VisitaResponse,
    VisitasPublicasResponse,
    VisitasResponse,
    VisitaStatusUpdate,
)
from app.services import conteudo_visita
from app.services import visita as visita_service
from app.services.auth import (
    exigir_administrador,
    get_current_user_claims,
    get_optional_user_claims,
    tem_papel_administrador,
)
from app.services.disponibilidade import consultar_visitas

router = APIRouter(prefix='/visitas', tags=['Visitas'])

T_Session = Annotated[Session, Depends(get_db)]


@router.get('/formulario', response_model=FormularioVisitaSchema, response_model_exclude_defaults=True)
def consultar_formulario_visita(db: T_Session):
    return conteudo_visita.consultar_formulario(db)


@router.put(
    '/formulario',
    response_model=FormularioVisitaSchema,
    response_model_exclude_defaults=True,
    dependencies=[Depends(exigir_administrador)],
)
def salvar_formulario_visita(formulario: FormularioVisitaSchema, db: T_Session):
    return conteudo_visita.salvar_formulario(db, formulario)


@router.get('/disponibilidade', response_model=DisponibilidadeVisitaResponse)
def get_disponibilidade_visitas(db: T_Session, data: date):
    return consultar_visitas(db, data)


@router.get('/', response_model=VisitasResponse, dependencies=[Depends(get_current_user_claims)])
def get_visitas(db: T_Session):
    return {'visitas': visita_service.get(db)}


@router.get('/pendentes', response_model=VisitasResponse, dependencies=[Depends(get_current_user_claims)])
def get_visitas_pendentes(db: T_Session):
    return {'visitas': visita_service.get(db, status_visita=StatusVisitaEnum.PENDENTE)}


@router.get('/aceitas', response_model=VisitasPublicasResponse)
def get_visitas_aceitas(db: T_Session):
    return {'visitas': visita_service.get(db, status_visita=StatusVisitaEnum.APROVADA)}


@router.get('/ordenadas', response_model=VisitasResponse, dependencies=[Depends(get_current_user_claims)])
def get_visitas_ordenadas(db: T_Session):
    return {'visitas': visita_service.get(db, ordenar_por_data=True)}


@router.post(
    '/',
    response_model=VisitaResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_visita(
    visita: VisitaCreate,
    tarefas: BackgroundTasks,
    db: T_Session,
    claims: Annotated[dict | None, Depends(get_optional_user_claims)],
):
    # A equipe com papel administrativo pode cadastrar uma visita já aprovada.
    status_visita = (
        StatusVisitaEnum.APROVADA if claims and tem_papel_administrador(claims) else StatusVisitaEnum.PENDENTE
    )
    return visita_service.create(
        db,
        visita,
        status_visita,
        tarefas,
    )


@router.patch('/{visita_id}/horario', response_model=VisitaResponse, dependencies=[Depends(exigir_administrador)])
def atualizar_horario_visita(visita_id: int, dados: VisitaHorarioUpdate, tarefas: BackgroundTasks, db: T_Session):
    visita = visita_service.atualizar_horario(db, visita_id, dados, tarefas)
    if visita is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Visita não encontrada.')
    return visita


@router.patch('/{visita_id}/status', response_model=VisitaResponse, dependencies=[Depends(exigir_administrador)])
def atualizar_status_visita(visita_id: int, dados: VisitaStatusUpdate, tarefas: BackgroundTasks, db: T_Session):
    visita = visita_service.atualizar_status(db, visita_id, dados.status, tarefas)
    if visita is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'Visita não encontrada.')
    return visita


# Preserva o contrato dos clientes antigos e o histórico usado pela equipe.
@router.delete(
    '/{visita_id}',
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(exigir_administrador)],
)
def cancelar_visita_legada(
    visita_id: int,
    tarefas: BackgroundTasks,
    db: T_Session,
):
    if visita_service.atualizar_status(db, visita_id, StatusVisitaEnum.CANCELADA, tarefas) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Visita não encontrada.',
        )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT,
    )
