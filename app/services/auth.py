"""Valida a identidade emitida pelo Keycloak e permite que cada rota declare a permissão exigida."""

from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwcrypto.common import JWException
from keycloak.exceptions import KeycloakError

from app.config.config import settings
from app.services.keycloak import criar_openid_keycloak

bearer_scheme = HTTPBearer(auto_error=False)


def validar_token_keycloak(token: str) -> dict:
    # O emissor público do token pode diferir do endereço usado pela API para alcançar o Keycloak.
    issuer = settings.keycloak_issuer_url or (
        f'{settings.keycloak_server_url.rstrip("/")}/realms/{settings.keycloak_realm}'
    )
    try:
        payload = criar_openid_keycloak().decode_token(
            token,
            validate=True,
            check_claims={'iss': issuer.rstrip('/'), 'exp': None, 'sub': None, 'aud': settings.keycloak_client_id},
        )
    except KeycloakError as exc:
        raise HTTPException(502, 'Nao foi possivel consultar o provedor de identidade.') from exc
    except (JWException, ValueError, TypeError, KeyError) as exc:
        raise HTTPException(401, 'Token invalido ou expirado.', headers={'WWW-Authenticate': 'Bearer'}) from exc
    return payload


def get_current_user_claims(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> dict:
    if credentials is None:
        raise HTTPException(401, 'Token Bearer nao informado.', headers={'WWW-Authenticate': 'Bearer'})
    return validar_token_keycloak(credentials.credentials)


def tem_papel_administrador(claims: dict) -> bool:
    realm_access = claims.get('realm_access')
    roles = realm_access.get('roles') if isinstance(realm_access, dict) else None
    return isinstance(roles, list) and 'administrador' in roles


def exigir_administrador(claims: Annotated[dict, Depends(get_current_user_claims)]) -> None:
    if not tem_papel_administrador(claims):
        raise HTTPException(403, 'Permissão administrativa necessária.')


# Rotas mistas admitem sessão ausente. Um Bearer apresentado ainda precisa ser válido.
def get_optional_user_claims(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> dict | None:
    if credentials is None:
        return None
    return validar_token_keycloak(credentials.credentials)
