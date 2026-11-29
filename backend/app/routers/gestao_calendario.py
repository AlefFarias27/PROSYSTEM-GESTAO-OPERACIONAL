"""Rotas do calendário de dias não úteis (gate + Central de Acesso). Contrato: docs/gestao-api.md.

  GET    /api/gestao/calendarios                    calendários com os dias não úteis
  POST   /api/gestao/calendarios                    novo (opcional: copiar os dias de outro)
  PUT    /api/gestao/calendarios/{id}               nome, vigência e descrição
  DELETE /api/gestao/calendarios/{id}               exclui (não se usado no prazo do balancete)
  PUT    /api/gestao/calendarios/{id}/dias          inclui ou altera um dia não útil
  DELETE /api/gestao/calendarios/{id}/dias/{data}   tira um dia
Todas as gravações devolvem a lista atualizada.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao import Calendario, CalendarioIn, DiaNaoUtilIn
from app.security.gate import usuario_logado
from app.services import gestao_calendario_service as cal
from app.services import gestao_service as gs
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao/calendarios", tags=["gestao"])
CalId = Annotated[str, Path(pattern=r"^[a-z0-9-]{1,40}$")]
DataDia = Annotated[str, Path(pattern=r"^\d{4}-\d{2}-\d{2}$")]


def _executa(fn, *args):
    try:
        return fn(*args)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("", response_model=ApiResponse[list[Calendario]])
def listar(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=cal.listar(db))


@router.post("", response_model=ApiResponse[list[Calendario]], status_code=201)
def criar(body: CalendarioIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(cal.criar, db, body, gs.login(u)))


@router.put("/{cid}", response_model=ApiResponse[list[Calendario]])
def alterar(body: CalendarioIn, cid: CalId, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(cal.alterar, db, cid, body, gs.login(u)))


@router.delete("/{cid}", response_model=ApiResponse[list[Calendario]])
def excluir(cid: CalId, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(cal.excluir, db, cid))


@router.put("/{cid}/dias", response_model=ApiResponse[list[Calendario]])
def gravar_dia(body: DiaNaoUtilIn, cid: CalId, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(cal.gravar_dia, db, cid, body, gs.login(u)))


@router.delete("/{cid}/dias/{data}", response_model=ApiResponse[list[Calendario]])
def excluir_dia(cid: CalId, data: DataDia, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(cal.excluir_dia, db, cid, data, gs.login(u)))
