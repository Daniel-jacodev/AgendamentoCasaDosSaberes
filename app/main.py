"""Reúne a inicialização e as rotas para que a API e seu contrato OpenAPI usem a mesma aplicação."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.config import settings
from app.config.database import init_db
from app.controllers.disponibilidade import router as disponibilidade_router
from app.controllers.evento import router as eventos_router
from app.controllers.exposicao import router as exposicoes_router
from app.controllers.relatorio import router as relatorios_router
from app.controllers.usuarios import router as usuarios_router
from app.controllers.visita import router as visitas_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Prepara o esquema antes de aceitar requisições que dependem das tabelas.
    init_db()
    yield


app = FastAPI(title='Agendamento Casa de Saberes', lifespan=lifespan)
# Permite que o navegador faça chamadas diretas e leia o nome sugerido nos downloads.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'],
    allow_headers=['Authorization', 'Content-Type'],
    expose_headers=['Content-Disposition'],
)
app.include_router(eventos_router)
app.include_router(disponibilidade_router)
app.include_router(usuarios_router)
app.include_router(visitas_router)
app.include_router(exposicoes_router)
app.include_router(relatorios_router)
