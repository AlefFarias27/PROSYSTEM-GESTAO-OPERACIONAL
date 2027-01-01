"""Planejamento de Atividades › Planejamento mensal + "De Acordo" (gate + Central de Acesso).

  POST /api/gestao/planejamento/gerar?competencia=AAAA-MM        gera/regenera a prévia (idempotente)
  GET  /api/gestao/planejamento/{competencia}                    cabeçalho do planejamento
  GET  /api/gestao/planejamento/{competencia}/itens               itens da prévia
  PUT  /api/gestao/planejamento/{competencia}/itens/{iid}         ajuste pontual de um item (exceção aprovada)
  POST /api/gestao/planejamento/{competencia}/submeter            em_elaboracao|em_ajuste -> aguardando_aprovacao
  POST /api/gestao/planejamento/{competencia}/aprovar             aguardando_aprovacao -> aprovado (em lote)
  POST /api/gestao/planejamento/{competencia}/devolver            aguardando_aprovacao -> em_ajuste
  POST /api/gestao/planejamento/{competencia}/liberar             aprovado -> liberado (cria as ocorrências)
  POST /api/gestao/planejamento/{competencia}/versao-complementar aprovado|liberado -> nova versão (snapshot)
  POST /api/gestao/planejamento/{competencia}/gerar-complementar  cria só o que falta (empresa/atividades
                                                                   opcionais) — não sobrescreve nada existente
  DELETE /api/gestao/planejamento/{competencia}                   apaga a competência inteira (bloqueia se
                                                                   houver ocorrência com trabalho registrado)
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao_planejamento import (
    AjusteItemIn, AprovarIn, DevolverIn, GerarComplementarIn, PlanejamentoExclusaoResultado, PlanejamentoItem,
    PlanejamentoMensal, VersaoComplementarIn,
)
from app.security.gate import usuario_logado
from app.services import gestao_planejamento_service as svc
from app.services import gestao_service as gs
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao/planejamento", tags=["gestao-planejamento"])
Competencia = Annotated[str, Path(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
ItemId = Annotated[int, Path(ge=1)]


def _executa(fn, *args):
    try:
        return fn(*args)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/gerar", response_model=ApiResponse[PlanejamentoMensal])
def gerar(competencia: Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")], db: Session = Depends(get_db),
          u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gerar_previa, db, competencia, gs.login(u)))


@router.get("/{competencia}", response_model=ApiResponse[PlanejamentoMensal])
def obter(competencia: Competencia, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.obter_planejamento, db, competencia))


@router.get("/{competencia}/itens", response_model=ApiResponse[list[PlanejamentoItem]])
def itens(competencia: Competencia, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.listar_itens, db, competencia))


@router.put("/{competencia}/itens/{iid}", response_model=ApiResponse[PlanejamentoItem])
def ajustar_item(body: AjusteItemIn, competencia: Competencia, iid: ItemId, db: Session = Depends(get_db),
                 u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.ajustar_item, db, competencia, iid, body.prazoInternoEfetivo,
                                      body.prazoLegalEfetivo, body.responsavel, body.revisor, gs.login(u)))


@router.post("/{competencia}/submeter", response_model=ApiResponse[PlanejamentoMensal])
def submeter(competencia: Competencia, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.submeter, db, competencia, gs.login(u)))


@router.post("/{competencia}/aprovar", response_model=ApiResponse[PlanejamentoMensal])
def aprovar(body: AprovarIn, competencia: Competencia, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.aprovar, db, competencia, body.observacao, gs.login(u)))


@router.post("/{competencia}/devolver", response_model=ApiResponse[PlanejamentoMensal])
def devolver(body: DevolverIn, competencia: Competencia, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.devolver, db, competencia, body.motivo, gs.login(u)))


@router.post("/{competencia}/liberar", response_model=ApiResponse[PlanejamentoMensal])
def liberar(competencia: Competencia, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.liberar, db, competencia, gs.login(u)))


@router.post("/{competencia}/versao-complementar", response_model=ApiResponse[PlanejamentoMensal])
def versao_complementar(body: VersaoComplementarIn, competencia: Competencia, db: Session = Depends(get_db),
                        u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.criar_versao_complementar, db, competencia, body.motivo, gs.login(u)))


@router.post("/{competencia}/gerar-complementar", response_model=ApiResponse[PlanejamentoMensal])
def gerar_complementar(body: GerarComplementarIn, competencia: Competencia, db: Session = Depends(get_db),
                       u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gerar_ocorrencias_complementares, db, competencia, gs.login(u),
                                      body.empresa, body.modeloIds or None))


@router.delete("/{competencia}", response_model=ApiResponse[PlanejamentoExclusaoResultado])
def excluir(competencia: Competencia, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_planejamento, db, competencia))
