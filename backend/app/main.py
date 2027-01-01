"""Montagem da aplicação FastAPI — ProSystem · Gestão Operacional.

Ordem (espelha o index.ts canônico):
  1. Rotas PÚBLICAS: /health, /sso, /logout            (fora do gate)
  2. GATE de sessão: SessionGuardMiddleware             (trava tudo abaixo)
  3. API protegida: /api/*
O SPA é servido pelo Nginx (frontend), que faz reverse-proxy de /api,/sso,/logout,/health
para cá — então o browser vê UMA origem só e o cookie httpOnly de sessão funciona.
"""
import logging

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse

from app.config import settings
from app.routers import (
    acesso, auth, gestao, gestao_balancete, gestao_calendario, gestao_catalogo, gestao_indicadores, gestao_listas,
    gestao_ocorrencias, gestao_planejamento, gestao_setor, gestao_validacao, gestao_vinculos,
)
from app.routers.permissao import exigir_permissao
from app.security.gate import SessionGuardMiddleware
from app.sso.router import router as sso_router

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("app")

app = FastAPI(title="ProSystem · Gestão Operacional API")

# CORS só é necessário se o front chamar em OUTRA origem. No padrão Nginx-proxy
# (mesma origem) fica desligado. Se precisar, defina CORS_ORIGIN no .env.
if settings.cors_origin:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.cors_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# GATE: adicionado por último => é o middleware mais externo (roda primeiro).
app.add_middleware(SessionGuardMiddleware)


# Entrada inválida (Pydantic) também sai no envelope corporativo { success, data, error }.
@app.exception_handler(RequestValidationError)
async def _entrada_invalida(_req: Request, exc: RequestValidationError):
    erros = []
    for e in exc.errors():
        campo = ".".join(str(p) for p in e.get("loc", ()) if p != "body")
        erros.append(f"{campo}: {e.get('msg')}" if campo else str(e.get("msg")))
    return JSONResponse(
        {"success": False, "data": None, "error": "Entrada inválida — " + "; ".join(erros)},
        status_code=422,
    )


# ---- Rotas PÚBLICAS (o gate as libera pelo carve-out em security/gate.py) ----
@app.get("/health", tags=["infra"])
def health():
    return {"status": "ok"}


app.include_router(sso_router)  # /sso, /logout

# ---- API protegida (só passa quem tem sessão) ----
app.include_router(auth.router)  # /api/auth/me
# Além da sessão, cada rota exige a permissão da tela (Central de Acesso, regras em services/acesso_telas.py).
_PERMISSAO = [Depends(exigir_permissao)]
app.include_router(acesso.router, dependencies=_PERMISSAO)  # /api/acesso/* (Central de Acesso)
app.include_router(gestao.router, dependencies=_PERMISSAO)  # /api/gestao/* (registros e cadastros)
app.include_router(gestao_balancete.router, dependencies=_PERMISSAO)  # /api/gestao/balancete/* (fechamento do balancete)
app.include_router(gestao_calendario.router, dependencies=_PERMISSAO)  # /api/gestao/calendarios/* (dias não úteis)
app.include_router(gestao_catalogo.router, dependencies=_PERMISSAO)  # /api/gestao/atividades-modelo|perfis|empresas/* (catálogo)
app.include_router(gestao_listas.router, dependencies=_PERMISSAO)  # /api/gestao/listas/{categoria}/* (combobox com criação)
app.include_router(gestao_planejamento.router, dependencies=_PERMISSAO)  # /api/gestao/planejamento/* (De Acordo mensal)
app.include_router(gestao_ocorrencias.router, dependencies=_PERMISSAO)  # /api/gestao/ocorrencias/* (execução)
app.include_router(gestao_validacao.router, dependencies=_PERMISSAO)  # /api/gestao/.../tipos-documento|regras-validacao, /api/gestao/mit/* (motor de comprovação fiscal)
app.include_router(gestao_vinculos.router, dependencies=_PERMISSAO)  # /api/gestao/vinculos/* (integração com o legado)
app.include_router(gestao_indicadores.router, dependencies=_PERMISSAO)  # /api/gestao/indicadores (Fase 5)
app.include_router(gestao_setor.router, dependencies=_PERMISSAO)  # /api/gestao/setores/* (organograma)


@app.on_event("startup")
def _startup():
    modo = "ATIVO (secrets presentes)" if settings.sso_configurado else "INERTE (defina SSO_* p/ ativar)"
    log.info("Gate SSO: %s | env=%s", modo, settings.env)
