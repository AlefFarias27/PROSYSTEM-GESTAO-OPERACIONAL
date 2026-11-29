"""Serviço de SSO (lado cliente) — troca do código + sincronização do usuário local.

Espelha `services/sso.service.ts` do modelo canônico (gestao-contratos).
O exchange é SERVIDOR-A-SERVIDOR: autentica pelo header X-SSO-Client-Secret,
nunca pelo cookie do browser.
"""
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.usuario import Usuario
from app.schemas import PortalUser, SessionUser


def trocar_codigo(code: str) -> PortalUser:
    """Troca o código de uso único pelos dados do usuário na Central.

    Lança se a resposta não for 2xx (código inválido/expirado/já usado) ou em erro de rede.
    """
    if not settings.portal_url:
        raise RuntimeError("PORTAL_URL não configurado")
    if not settings.sso_client_secret:
        raise RuntimeError("SSO_CLIENT_SECRET não configurado")

    resp = httpx.post(
        f"{settings.portal_url}/api/sso/exchange",
        headers={"X-SSO-Client-Secret": settings.sso_client_secret},
        json={"code": code},
        timeout=8.0,
    )
    resp.raise_for_status()
    dados = resp.json()
    if not dados.get("username"):
        raise ValueError("Resposta do portal sem username")
    return PortalUser(**dados)


def sincronizar_usuario_local(db: Session, portal: PortalUser) -> SessionUser:
    """Upsert do usuário do portal na tabela local (por e-mail). Sem senha local."""
    email = (portal.username if "@" in portal.username else f"{portal.username}@projeart.ind.br").lower().strip()

    local = db.execute(select(Usuario).where(Usuario.email == email)).scalar_one_or_none()
    if local is None:
        local = Usuario(email=email, nome=portal.nome, senha_hash="!sso", portal_id=portal.id)
        db.add(local)
    else:
        local.nome = portal.nome
        local.portal_id = portal.id
    db.commit()
    db.refresh(local)

    return SessionUser(
        id=local.id,
        username=portal.username,
        nome=portal.nome,
        role=portal.role,
        portal_id=portal.id,
    )
