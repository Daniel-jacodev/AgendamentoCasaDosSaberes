"""Valida as informações necessárias à mediação e limita os dados incluídos na agenda pública."""

from datetime import datetime
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.models.visita import (
    NaturezaInstituicaoEnum,
    StatusVisitaEnum,
)
from app.services.horario_service import horario_local


class VisitaBase(BaseModel):
    nome_responsavel: str = Field(
        min_length=3,
        max_length=120,
    )

    email: EmailStr

    telefone: str = Field(
        min_length=8,
        max_length=20,
    )

    formacao: str | None = Field(
        default=None,
        max_length=150,
    )

    disciplina: str | None = Field(
        default=None,
        max_length=150,
    )

    instituicao: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
    )

    natureza_instituicao: NaturezaInstituicaoEnum | None = None

    grau_escolaridade: str | None = Field(
        default=None,
        max_length=100,
    )

    curso_semestre: str | None = Field(
        default=None,
        max_length=150,
    )

    quantidade_pessoas: int = Field(
        gt=0,
    )

    faixa_etaria: str | None = Field(
        default=None,
        max_length=100,
    )

    composicao_grupo: str | None = Field(
        default=None,
        max_length=1000,
    )

    possui_pcd: bool = False

    tipos_deficiencia: str | None = Field(
        default=None,
        max_length=1000,
    )

    quantidade_pcd: int | None = Field(
        default=None,
        ge=0,
    )

    data_inicio: datetime
    data_fim: datetime

    observacoes: str | None = Field(
        default=None,
        max_length=1000,
    )

    aceitou_termos: bool = False


class VisitaCreate(VisitaBase):
    @field_validator('data_inicio', 'data_fim')
    @classmethod
    def normalizar_horario(cls, valor: datetime) -> datetime:
        return horario_local(valor)

    @model_validator(mode='after')
    def validar_periodo(self) -> Self:
        if self.data_fim <= self.data_inicio:
            raise ValueError('A data de fim deve ser posterior à data de início.')

        return self

    # Mantém os detalhes de acessibilidade coerentes com a composição informada do grupo.
    @model_validator(mode='after')
    def validar_pcd(self) -> Self:
        if not self.possui_pcd:
            self.tipos_deficiencia = None
            self.quantidade_pcd = None

        elif self.quantidade_pcd is None or self.quantidade_pcd <= 0:
            raise ValueError('Informe a quantidade de pessoas com deficiência.')

        return self


class VisitaResponse(VisitaBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: StatusVisitaEnum


class VisitaHorarioUpdate(BaseModel):
    data_inicio: datetime
    data_fim: datetime

    @field_validator('data_inicio', 'data_fim')
    @classmethod
    def normalizar_horario(cls, valor: datetime) -> datetime:
        return horario_local(valor)


class VisitaStatusUpdate(BaseModel):
    status: Literal[StatusVisitaEnum.APROVADA, StatusVisitaEnum.NEGADA, StatusVisitaEnum.CANCELADA]


class VisitasResponse(BaseModel):
    visitas: list[VisitaResponse]


# O visitante só precisa saber quando o horário está ocupado por uma visita aprovada.
class VisitaPublicaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: Literal[StatusVisitaEnum.APROVADA]
    data_inicio: datetime
    data_fim: datetime


class VisitasPublicasResponse(BaseModel):
    visitas: list[VisitaPublicaResponse]
