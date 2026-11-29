"""Rotas PÚBLICAS do handoff de SSO — ficam FORA do gate (ver security/gate.py).

  GET  /sso?code=<código>  -> troca o código, cria a sessão local e redireciona p/ '/'
  GET|POST /logout         -> destrói a sessão e volta ao portal
"""
import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse

from app.config import settings
from app.database import get_db
from app.schemas import SessionUser
from app.security.session import definir_cookie_sessao, ler_sessao, limpar_cookie_sessao
from app.sso.service import sincronizar_usuario_local, trocar_codigo

log = logging.getLogger("sso")
router = APIRouter()


@router.get("/sso")
def sso_login(request: Request, code: str | None = None, db: Session = Depends(get_db)):
    """Ponto de entrada do handoff vindo da Central de Acessos."""
    # Já autenticado -> não re-troca o código.
    if ler_sessao(request):
        return RedirectResponse("/", status_code=302)

    destino_portal = settings.portal_login_url or "/"
    if not code:
        # Dev local sem a Central: sessão de desenvolvedor, só com DEV_LOGIN_SEM_SSO=true
        # e sem segredos de SSO. Evita o loop SPA -> /sso -> / sem portal configurado.
        if settings.dev_login_sem_sso and not settings.sso_configurado:
            log.warning("DEV_LOGIN_SEM_SSO ativo: sessão local de desenvolvedor criada")
            resp = RedirectResponse("/", status_code=302)
            dev = SessionUser(id=0, username="dev", nome="Desenvolvedor", role="admin")
            definir_cookie_sessao(request, resp, dev)
            return resp
        return RedirectResponse(destino_portal, status_code=302)

    try:
        portal_user = trocar_codigo(code)
        sessao = sincronizar_usuario_local(db, portal_user)
    except Exception as exc:  # código inválido/expirado/já usado ou erro de rede
        log.warning("Falha no exchange de SSO: %s", exc)
        return RedirectResponse(destino_portal, status_code=302)

    resp = RedirectResponse("/", status_code=302)
    definir_cookie_sessao(request, resp, sessao)
    return resp


@router.api_route("/logout", methods=["GET", "POST"])
def logout(request: Request):
    """Destrói a sessão (limpa o cookie) e volta ao portal."""
    resp = RedirectResponse(settings.portal_login_url or "/", status_code=302)
    limpar_cookie_sessao(request, resp)
    return resp
