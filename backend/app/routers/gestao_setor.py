"""Gestão Operacional › Setores (gate + Central de Acesso). Contrato novo — documentar em
`docs/gestao-api.md` quando o módulo estabilizar.

  GET/PUT/DELETE /api/gestao/setores[/{id}]              setor (agrupador nomeado)
  PUT/DELETE     /api/gestao/setores/membros[/{id}]       vínculo pessoa↔setor, com cargo/superior/vigência
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao_setor import Setor, SetorIn, SetorMembro, SetorMembroIn
from app.security.gate import usuario_logado
from app.services import gestao_setor_service as svc
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao/setores", tags=["gestao-setores"])
Id = Annotated[int, Path(ge=1)]


def _executa(fn, *args):
    try:
        return fn(*args)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("", response_model=ApiResponse[list[Setor]])
def listar(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_setores(db))


@router.post("", response_model=ApiResponse[Setor])
def criar(body: SetorIn, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_setor, db, body, None))


@router.put("/membros", response_model=ApiResponse[SetorMembro])
def gravar_membro(body: SetorMembroIn, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_membro, db, body))


@router.delete("/membros/{mid}", response_model=ApiResponse[None])
def excluir_membro(mid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_membro, db, mid)
    return ApiResponse(data=None)


# As rotas literais acima («/membros») precisam vir ANTES das parametrizadas («/{sid}») — senão o Starlette
# casa "/setores/membros" com "/{sid}" primeiro e quebra na conversão de "membros" para int.
@router.put("/{sid}", response_model=ApiResponse[Setor])
def alterar(sid: Id, body: SetorIn, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_setor, db, body, sid))


@router.delete("/{sid}", response_model=ApiResponse[None])
def excluir(sid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_setor, db, sid)
    return ApiResponse(data=None)
