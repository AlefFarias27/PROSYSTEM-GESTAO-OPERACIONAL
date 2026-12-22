"""Planejamento de Atividades › Execução de ocorrências (gate + Central de Acesso).

  GET  /api/gestao/ocorrencias?escopo=todos|meus       lista (gestor: todos ou só os seus; demais: só os seus)
  GET  /api/gestao/ocorrencias/{id}                    uma ocorrência
  PUT  /api/gestao/ocorrencias/{id}/status             transição de situação (bloqueios na conclusão)
  PUT  /api/gestao/ocorrencias/{id}/checklist/{item}   marca/desmarca um item do checklist
  POST /api/gestao/ocorrencias/{id}/checklist/{item}/iniciar  marca o início da etapa (idempotente)
  POST /api/gestao/ocorrencias/{id}/evidencias          anexa evidência (referência textual/link)
  POST /api/gestao/ocorrencias/{id}/revisao             revisor aceita ou recusa
  PUT  /api/gestao/ocorrencias/{id}/dependencias        adiciona/atualiza uma dependência (só gestor)
  DELETE /api/gestao/ocorrencias/{id}/dependencias/{did} remove uma dependência (só gestor)
"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao_planejamento import DependenciaOcorrenciaIn, EvidenciaIn, Ocorrencia, RevisaoIn, TransicaoStatusIn
from app.security.gate import usuario_logado
from app.services import gestao_execucao_service as svc
from app.services.gestao_execucao_service import SemPermissao
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao/ocorrencias", tags=["gestao-ocorrencias"])
Id = Annotated[int, Path(ge=1)]


def _executa(fn, *args):
    try:
        return fn(*args)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SemPermissao as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("", response_model=ApiResponse[list[Ocorrencia]])
def listar(escopo: Literal["todos", "meus"] = Query("todos"), db: Session = Depends(get_db),
          u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_ocorrencias(db, u, escopo))


@router.get("/{oid}", response_model=ApiResponse[Ocorrencia])
def obter(oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.obter_ocorrencia, db, u, oid))


@router.put("/{oid}/status", response_model=ApiResponse[Ocorrencia])
def transicionar_status(body: TransicaoStatusIn, oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.transicionar_status, db, u, oid, body.situacao, body.observacao))


@router.put("/{oid}/checklist/{item_id}", response_model=ApiResponse[Ocorrencia])
def marcar_checklist(oid: Id, item_id: Id, concluido: bool = Query(...), db: Session = Depends(get_db),
                     u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.marcar_checklist_item, db, u, oid, item_id, concluido))


@router.post("/{oid}/checklist/{item_id}/iniciar", response_model=ApiResponse[Ocorrencia])
def iniciar_checklist(oid: Id, item_id: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.iniciar_checklist_item, db, u, oid, item_id))


@router.post("/{oid}/evidencias", response_model=ApiResponse[Ocorrencia], status_code=201)
def anexar_evidencia(body: EvidenciaIn, oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.anexar_evidencia, db, u, oid, body.descricao, body.referencia))


@router.post("/{oid}/revisao", response_model=ApiResponse[Ocorrencia])
def revisar(body: RevisaoIn, oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.revisar, db, u, oid, body.aceita, body.observacao))


@router.put("/{oid}/dependencias", response_model=ApiResponse[Ocorrencia])
def gravar_dependencia(body: DependenciaOcorrenciaIn, oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_dependencia, db, u, oid, body.predecessoraOcorrenciaId, body.obrigatoria))


@router.delete("/{oid}/dependencias/{dep_id}", response_model=ApiResponse[Ocorrencia])
def excluir_dependencia(oid: Id, dep_id: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_dependencia, db, u, oid, dep_id))
