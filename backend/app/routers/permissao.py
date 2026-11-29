"""Trava de permissão das rotas da API (Central de Acesso).

Dependência aplicada aos routers dos módulos no `main.py`: acha a regra da rota em
`services/acesso_telas.ROTAS` («MÉTODO /caminho/{param}») e confere se o usuário da sessão
tem a tela no nível exigido. Rota sem regra = negada (nada novo fica aberto por esquecimento).
Usa uma sessão de banco própria: a da rota pode abrir transação com `db.begin()` depois.
"""
from fastapi import HTTPException, Request

from app.database import SessionLocal
from app.security.gate import usuario_logado
from app.services import acesso_service
from app.services.acesso_telas import EDITAR, ROTAS

SEM_PERMISSAO = {
    "ver": "Você não tem acesso a esta tela. Peça a liberação ao administrador na Central de Acesso.",
    EDITAR: "Você só pode visualizar esta tela. Para alterar, peça a permissão de edição na Central de Acesso.",
}


def chave_da_rota(request: Request) -> str:
    rota = request.scope.get("route")
    metodo = "GET" if request.method == "HEAD" else request.method
    return f"{metodo} {getattr(rota, 'path', request.url.path)}"


def exigir_permissao(request: Request) -> None:
    regra = ROTAS.get(chave_da_rota(request))
    if regra is None:
        raise HTTPException(status_code=403, detail="Rota sem regra de acesso cadastrada.")
    telas, nivel = regra
    if callable(telas):
        telas = telas(request.path_params)
    usuario = usuario_logado(request)
    with SessionLocal() as db:
        if not acesso_service.permissoes(db, usuario).pode(telas, nivel):
            raise HTTPException(status_code=403, detail=SEM_PERMISSAO[nivel])
