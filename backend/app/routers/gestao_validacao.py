"""Motor de comprovação fiscal (Fase 6) › cadastro: tipos de documento (+ campos) e regras de validação por
atividade-modelo, e os cadastros de apoio do MIT (códigos, conta×tributo, prazos).

  GET    /api/gestao/atividades-modelo/{mid}/tipos-documento              lista
  PUT    /api/gestao/atividades-modelo/{mid}/tipos-documento/{tid}        grava (tid=0 cria)
  DELETE /api/gestao/atividades-modelo/{mid}/tipos-documento/{tid}        exclui
  GET    /api/gestao/atividades-modelo/{mid}/regras-validacao             lista
  PUT    /api/gestao/atividades-modelo/{mid}/regras-validacao/{rid}       grava (rid=0 cria)
  DELETE /api/gestao/atividades-modelo/{mid}/regras-validacao/{rid}       exclui
  GET/PUT/DELETE /api/gestao/mit/codigos[/{id}]                           cadastro de apoio do MIT
  GET/PUT/DELETE /api/gestao/mit/conta-tributo[/{id}]
  GET/PUT/DELETE /api/gestao/mit/prazos[/{id}]
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao_validacao import (
    MitCodigo, MitCodigoIn, MitContaTributo, MitContaTributoIn, MitPrazo, MitPrazoIn, RegraValidacao,
    RegraValidacaoIn, TipoDocumento, TipoDocumentoIn,
)
from app.security.gate import usuario_logado
from app.services import gestao_service as gs
from app.services import gestao_validacao_cadastro_service as svc
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao", tags=["gestao-validacao-cadastro"])
Id = Annotated[int, Path(ge=1)]


def _executa(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/atividades-modelo/{mid}/tipos-documento", response_model=ApiResponse[list[TipoDocumento]])
def listar_tipos_documento(mid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_tipos_documento(db, mid))


@router.put("/atividades-modelo/{mid}/tipos-documento/{tid}", response_model=ApiResponse[TipoDocumento])
def gravar_tipo_documento(body: TipoDocumentoIn, mid: Id, tid: int = Path(ge=0), db: Session = Depends(get_db),
                         u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_tipo_documento, db, mid, tid or None, body, gs.login(u)))


@router.delete("/atividades-modelo/{mid}/tipos-documento/{tid}", response_model=ApiResponse[None])
def excluir_tipo_documento(mid: Id, tid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_tipo_documento, db, mid, tid)
    return ApiResponse(data=None)


@router.get("/atividades-modelo/{mid}/regras-validacao", response_model=ApiResponse[list[RegraValidacao]])
def listar_regras(mid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_regras(db, mid))


@router.put("/atividades-modelo/{mid}/regras-validacao/{rid}", response_model=ApiResponse[RegraValidacao])
def gravar_regra(body: RegraValidacaoIn, mid: Id, rid: int = Path(ge=0), db: Session = Depends(get_db),
                 u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_regra, db, mid, rid or None, body, gs.login(u)))


@router.delete("/atividades-modelo/{mid}/regras-validacao/{rid}", response_model=ApiResponse[None])
def excluir_regra(mid: Id, rid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_regra, db, mid, rid)
    return ApiResponse(data=None)


@router.get("/mit/codigos", response_model=ApiResponse[list[MitCodigo]])
def listar_mit_codigos(db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_mit_codigos(db))


@router.put("/mit/codigos/{cid}", response_model=ApiResponse[MitCodigo])
def gravar_mit_codigo(body: MitCodigoIn, cid: int = Path(ge=0), db: Session = Depends(get_db),
                      u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_mit_codigo, db, cid or None, body, gs.login(u)))


@router.delete("/mit/codigos/{cid}", response_model=ApiResponse[None])
def excluir_mit_codigo(cid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_mit_codigo, db, cid)
    return ApiResponse(data=None)


@router.get("/mit/conta-tributo", response_model=ApiResponse[list[MitContaTributo]])
def listar_mit_conta_tributo(db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_mit_conta_tributo(db))


@router.put("/mit/conta-tributo/{cid}", response_model=ApiResponse[MitContaTributo])
def gravar_mit_conta_tributo(body: MitContaTributoIn, cid: int = Path(ge=0), db: Session = Depends(get_db),
                             u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_mit_conta_tributo, db, cid or None, body, gs.login(u)))


@router.delete("/mit/conta-tributo/{cid}", response_model=ApiResponse[None])
def excluir_mit_conta_tributo(cid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_mit_conta_tributo, db, cid)
    return ApiResponse(data=None)


@router.get("/mit/prazos", response_model=ApiResponse[list[MitPrazo]])
def listar_mit_prazos(db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_mit_prazos(db))


@router.put("/mit/prazos/{pid}", response_model=ApiResponse[MitPrazo])
def gravar_mit_prazo(body: MitPrazoIn, pid: int = Path(ge=0), db: Session = Depends(get_db),
                     u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_mit_prazo, db, pid or None, body, gs.login(u)))


@router.delete("/mit/prazos/{pid}", response_model=ApiResponse[None])
def excluir_mit_prazo(pid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_mit_prazo, db, pid)
    return ApiResponse(data=None)
