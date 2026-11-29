"""Sessão local stateless: um JWT assinado com SESSION_SECRET guardado num cookie
httpOnly `sessao`. Não há store no servidor — funciona com múltiplas réplicas.
O SESSION_SECRET (e o SSO_CLIENT_SECRET) nunca chegam ao browser.

Espelha o `services/session.ts` do modelo canônico (gestao-contratos).
"""
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Request, Response

from app.config import settings
from app.schemas import SessionUser

SESSION_COOKIE = "sessao"
MAX_AGE_S = 7 * 24 * 60 * 60  # 7 dias
ALGO = "HS256"


def assinar_sessao(user: SessionUser) -> str:
    exp = datetime.now(timezone.utc) + timedelta(seconds=MAX_AGE_S)
    payload = {**user.model_dump(), "exp": exp}
    return jwt.encode(payload, settings.session_secret, algorithm=ALGO)


def ler_sessao(request: Request) -> SessionUser | None:
    """Lê e valida a sessão do cookie. Retorna None se ausente/inválida/expirada."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.session_secret, algorithms=[ALGO])
        return SessionUser(
            id=payload["id"],
            username=payload["username"],
            nome=payload["nome"],
            role=payload["role"],
            portal_id=payload.get("portal_id"),
        )
    except (jwt.PyJWTError, KeyError):
        return None


def _cookie_seguro(request: Request) -> bool:
    """Secure quando a conexão original é HTTPS (respeita X-Forwarded-Proto atrás do proxy)."""
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return proto == "https"


def definir_cookie_sessao(request: Request, response: Response, user: SessionUser) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        assinar_sessao(user),
        max_age=MAX_AGE_S,
        httponly=True,
        samesite="lax",
        secure=_cookie_seguro(request),
        path="/",
    )


def limpar_cookie_sessao(request: Request, response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        httponly=True,
        samesite="lax",
        secure=_cookie_seguro(request),
        path="/",
    )
