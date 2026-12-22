"""Planejamento de Atividades › Vínculo com o legado (gate + Central de Acesso).

  GET    /api/gestao/vinculos/mapeamento?empresa=X        mapeamentos (empresa+atividade → registro legado)
  PUT    /api/gestao/vinculos/mapeamento?empresa=X         grava um mapeamento
  DELETE /api/gestao/vinculos/mapeamento/{mid}?empresa=X   remove um mapeamento
  GET    /api/gestao/vinculos?empresa=X                    vínculos já criados (1 por ocorrência liberada)
  POST   /api/gestao/vinculos/reconciliar?empresa=X         relê o legado e reaplica (idempotente)
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao_planejamento import MapeamentoLegado, MapeamentoLegadoIn, ReconciliarOut, VinculoLegado
from app.security.gate import usuario_logado
from app.services import gestao_service as gs
from app.services import gestao_sync_service as svc
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao/vinculos", tags=["gestao-vinculos"])
Empresa = Annotated[str, Query(pattern=r"^\d{1,20}$")]
Id = Annotated[int, Path(ge=1)]


def _executa(fn, *args):
    try:
        return fn(*args)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/mapeamento", response_model=ApiResponse[list[MapeamentoLegado]])
def listar_mapeamento(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.mapeamentos(db, empresa))


@router.put("/mapeamento", response_model=ApiResponse[list[MapeamentoLegado]])
def gravar_mapeamento(body: MapeamentoLegadoIn, empresa: Empresa, db: Session = Depends(get_db),
                      u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_mapeamento, db, empresa, body, gs.login(u)))


@router.delete("/mapeamento/{mid}", response_model=ApiResponse[list[MapeamentoLegado]])
def excluir_mapeamento(mid: Id, empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_mapeamento, db, empresa, mid))


@router.get("", response_model=ApiResponse[list[VinculoLegado]])
def listar_vinculos(empresa: str | None = None, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_vinculos(db, empresa))


@router.post("/reconciliar", response_model=ApiResponse[ReconciliarOut])
def reconciliar(empresa: str | None = None, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    atualizados, total = svc.reconciliar(db, empresa)
    return ApiResponse(data=ReconciliarOut(atualizados=atualizados, total=total))
