"""Expõe cadastro, sessão e perfil ao frontend sem entregar a ele o segredo do cliente Keycloak."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.schemas.usuarios import LoginRequest, LoginResponse, RefreshRequest, UsuarioCreate, UsuarioResponse
from app.services.auth import get_current_user_claims
from app.services.keycloak import criar_usuario, login_keycloak, obter_usuario_keycloak, renovar_keycloak

router = APIRouter(prefix='/usuarios', tags=['Usuarios'])


@router.post('', response_model=UsuarioResponse, status_code=status.HTTP_201_CREATED)
def cadastrar_usuario(usuario: UsuarioCreate):
    return criar_usuario(usuario)


# Login e renovação orientam os clientes a não armazenar em cache respostas com tokens.
@router.post('/login', response_model=LoginResponse)
def login(dados: LoginRequest, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Pragma'] = 'no-cache'
    return login_keycloak(dados)


@router.post('/refresh', response_model=LoginResponse)
def renovar(dados: RefreshRequest, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Pragma'] = 'no-cache'
    return renovar_keycloak(dados.refresh_token.get_secret_value())


@router.get('/me', response_model=UsuarioResponse)
def perfil(claims: Annotated[dict, Depends(get_current_user_claims)]):
    # Consulta o cadastro pelo identificador emitido pelo Keycloak para retornar o perfil atual.
    return obter_usuario_keycloak(claims['sub'])
