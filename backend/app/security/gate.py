"""Gate de sessão (SSO).

Duas peças, espelhando o `sessionGuard` do modelo canônico:

1. `SessionGuardMiddleware` — trava GLOBAL. Tudo que não for rota pública exige
   sessão válida. Sem sessão:
     - requisições `/api/*`  -> 401 JSON  { success:false, error }
     - demais rotas          -> redirect  para o login do portal
   É esta trava que impede acesso por URL direta, mesmo se um handler esquecer de
   declarar a dependência.

2. `usuario_logado` — dependency p/ os handlers lerem o usuário da sessão.

Rotas públicas (carve-out): ficam FORA do gate. Adicione aqui rotas que devem
funcionar sem login (ex.: /health, /sso, /logout, e páginas realmente públicas).
"""
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, RedirectResponse

from app.config import settings
from app.schemas import SessionUser
from app.security.session import ler_sessao

# Prefixos liberados sem sessão. Ajuste o carve-out da sua app aqui.
ROTAS_PUBLICAS = ("/health", "/sso", "/logout")


def _e_publica(path: str) -> bool:
    return any(path == p or path.startswith(p + "/") or path == p for p in ROTAS_PUBLICAS)


class SessionGuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Libera rotas públicas e o preflight CORS.
        if request.method == "OPTIONS" or _e_publica(path):
            return await call_next(request)

        sessao = ler_sessao(request)
        if sessao is None:
            if path.startswith("/api"):
                return JSONResponse(
                    {"success": False, "error": "Não autenticado"}, status_code=401
                )
            # Página sem sessão -> volta ao portal (ou raiz, se SSO não configurado).
            destino = settings.portal_login_url or "/"
            return RedirectResponse(destino, status_code=302)

        # Disponibiliza o usuário para os handlers (request.state.usuario).
        request.state.usuario = sessao
        return await call_next(request)


def usuario_logado(request: Request) -> SessionUser:
    """Dependency: devolve o usuário posto pelo gate. Use em handlers protegidos."""
    return request.state.usuario
