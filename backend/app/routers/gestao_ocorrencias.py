"""Planejamento de Atividades › Execução de ocorrências (gate + Central de Acesso).

  GET  /api/gestao/ocorrencias?escopo=todos|meus       lista (gestor: todos ou só os seus; demais: só os seus)
  GET  /api/gestao/ocorrencias/{id}                    uma ocorrência
  PUT  /api/gestao/ocorrencias/{id}/status             transição de situação (bloqueios na conclusão)
  PUT  /api/gestao/ocorrencias/{id}/checklist/{item}   marca/desmarca um item do checklist
  POST /api/gestao/ocorrencias/{id}/checklist/{item}/iniciar  marca o início da etapa (idempotente)
  POST /api/gestao/ocorrencias/{id}/evidencias          anexa evidência (referência textual/link)
  POST /api/gestao/ocorrencias/{id}/evidencias/{eid}/anexos        anexa arquivo a uma evidência
  GET  /api/gestao/ocorrencias/{id}/evidencias/{eid}/anexos/{aid}/arquivo  baixa o arquivo anexado
  DELETE /api/gestao/ocorrencias/{id}/evidencias/{eid}/anexos/{aid}      exclui um anexo enviado por engano
  POST /api/gestao/ocorrencias/{id}/evidencias/{eid}/validar       roda o motor de validação (MIT etc.)
  GET  /api/gestao/ocorrencias/{id}/evidencias/{eid}/validacoes    histórico de execuções de validação
  POST /api/gestao/ocorrencias/{id}/evidencias/{eid}/validacoes/{vid}/liberar  gestor aprova reprovação (conclui)
  POST /api/gestao/ocorrencias/{id}/evidencias/{eid}/validacoes/{vid}/recusar  gestor recusa (volta a pendente)
  POST /api/gestao/ocorrencias/{id}/revisao             revisor aceita ou recusa
  PUT  /api/gestao/ocorrencias/{id}/dependencias        adiciona/atualiza uma dependência (só gestor)
  DELETE /api/gestao/ocorrencias/{id}/dependencias/{did} remove uma dependência (só gestor)
  GET/POST /api/gestao/ocorrencias/{id}/comentarios · PUT/DELETE /comentarios/{cid}  comentários da ocorrência
"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao import Comentario, ComentarioEditarIn, ComentarioIn
from app.schemas_gestao_planejamento import DependenciaOcorrenciaIn, EvidenciaIn, Ocorrencia, RevisaoIn, TransicaoStatusIn
from app.schemas_gestao_validacao import LiberarExcecaoIn, ValidacaoExecucao
from app.security.gate import usuario_logado
from app.services import gestao_comentarios_service as comentarios
from app.services import gestao_execucao_service as svc
from app.services import gestao_validacao_service as validacao_svc
from app.services.gestao_comentarios_service import SemPermissao as SemPermissaoComentario
from app.services.gestao_execucao_service import SemPermissao
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao/ocorrencias", tags=["gestao-ocorrencias"])
Id = Annotated[int, Path(ge=1)]


def _executa(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (SemPermissao, SemPermissaoComentario) as exc:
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


@router.post("/{oid}/evidencias/{eid}/anexos", response_model=ApiResponse[Ocorrencia], status_code=201)
async def anexar_arquivo(oid: Id, eid: Id, arquivo: UploadFile = File(...), tipoDocumentoCodigo: str = Form(""),
                         db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    conteudo = await arquivo.read()
    return ApiResponse(data=_executa(
        svc.anexar_arquivo, db, u, oid, eid, nome_original=arquivo.filename or "arquivo",
        mime_tipo=arquivo.content_type or "", conteudo=conteudo, tipo_documento_codigo=tipoDocumentoCodigo.strip()))


@router.get("/{oid}/evidencias/{eid}/anexos/{aid}/arquivo")
def baixar_anexo(oid: Id, eid: Id, aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    anexo = _executa(svc.obter_anexo, db, u, oid, eid, aid)
    return FileResponse(anexo.caminho, media_type=anexo.mime_tipo or "application/octet-stream", filename=anexo.nome_original)


@router.delete("/{oid}/evidencias/{eid}/anexos/{aid}", response_model=ApiResponse[Ocorrencia])
def excluir_anexo(oid: Id, eid: Id, aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_anexo, db, u, oid, eid, aid))


@router.post("/{oid}/evidencias/{eid}/validar", response_model=ApiResponse[ValidacaoExecucao], status_code=201)
def validar(oid: Id, eid: Id, motivoRetificacao: str = Query(""), resultadoIrpj: str = Query(""),
           resultadoCsll: str = Query(""), db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(
        validacao_svc.validar_evidencia, db, u, oid, eid, motivoRetificacao, resultadoIrpj, resultadoCsll))


@router.get("/{oid}/evidencias/{eid}/validacoes", response_model=ApiResponse[list[ValidacaoExecucao]])
def listar_validacoes(oid: Id, eid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(validacao_svc.listar_execucoes, db, u, oid, eid))


@router.post("/{oid}/evidencias/{eid}/validacoes/{vid}/liberar", response_model=ApiResponse[ValidacaoExecucao])
def liberar_validacao(body: LiberarExcecaoIn, oid: Id, eid: Id, vid: Id, db: Session = Depends(get_db),
                      u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(validacao_svc.liberar_excecao, db, u, oid, eid, vid, body.motivo))


@router.post("/{oid}/evidencias/{eid}/validacoes/{vid}/recusar", response_model=ApiResponse[ValidacaoExecucao])
def recusar_validacao(body: LiberarExcecaoIn, oid: Id, eid: Id, vid: Id, db: Session = Depends(get_db),
                      u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(validacao_svc.recusar_liberacao, db, u, oid, eid, vid, body.motivo))


@router.post("/{oid}/revisao", response_model=ApiResponse[Ocorrencia])
def revisar(body: RevisaoIn, oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.revisar, db, u, oid, body.aceita, body.observacao))


@router.put("/{oid}/dependencias", response_model=ApiResponse[Ocorrencia])
def gravar_dependencia(body: DependenciaOcorrenciaIn, oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_dependencia, db, u, oid, body.predecessoraOcorrenciaId, body.obrigatoria))


@router.delete("/{oid}/dependencias/{dep_id}", response_model=ApiResponse[Ocorrencia])
def excluir_dependencia(oid: Id, dep_id: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_dependencia, db, u, oid, dep_id))


# ---------------------------------------------------------------- comentários da ocorrência ----
@router.get("/{oid}/comentarios", response_model=ApiResponse[list[Comentario]])
def listar_comentarios(oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.obter_ocorrencia, db, u, oid)
    return ApiResponse(data=comentarios.listar(db, u, "ocorrencia", str(oid)))


@router.post("/{oid}/comentarios", response_model=ApiResponse[Comentario], status_code=201)
def criar_comentario(body: ComentarioIn, oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.obter_ocorrencia, db, u, oid)
    return ApiResponse(data=_executa(comentarios.criar, db, u, "ocorrencia", str(oid), body.texto, body.respostaA))


@router.put("/{oid}/comentarios/{cid}", response_model=ApiResponse[Comentario])
def editar_comentario(body: ComentarioEditarIn, oid: Id, cid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(comentarios.editar, db, u, cid, body.texto))


@router.delete("/{oid}/comentarios/{cid}", response_model=ApiResponse[None])
def excluir_comentario(oid: Id, cid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(comentarios.excluir, db, u, cid)
    return ApiResponse(data=None)
