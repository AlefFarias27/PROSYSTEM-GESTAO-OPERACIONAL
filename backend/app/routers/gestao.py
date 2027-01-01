"""Rotas da Gestão Operacional (protegidas pelo gate e pela Central de Acesso). Contrato: docs/gestao-api.md.

  GET    /api/gestao/contexto                          usuário, se é gestor, usuários da Central e empresas do Focco
  GET    /api/gestao/registros?escopo=todos|meus       tudo o que a pessoa pode ver (gestor: todos ou só os seus)
  GET    /api/gestao/atividades/{id}/conclusoes        histórico de conclusões
  POST   /api/gestao/atividades/{id}/concluir          conclui a ocorrência em aberto (próximo vencimento anda)
  POST   /api/gestao/atividades/{id}/desfazer          desfaz a última conclusão
  PUT    /api/gestao/processos/{id}/acompanhamento     situação, próximo prazo e observações (responsável)
  PUT    /api/gestao/intimacoes/{id}/acompanhamento    situação e observações (responsável)
  POST · PUT /{id} · DELETE /{id}  em /api/gestao/{obrigacoes|certificados|atividades|processos|intimacoes}   cadastros
  GET /api/gestao/atividades/{id}/comentarios · POST · PUT/DELETE /comentarios/{cid}   comentários da atividade
O fechamento do balancete (árvore do plano) fica em `routers/gestao_balancete.py`; os comentários de
ocorrências ficam em `routers/gestao_ocorrencias.py` (ver `gestao_comentarios_service.py` para o modelo comum).
"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.gestao import GestaoAtividade, GestaoCertificado, GestaoIntimacao, GestaoProcesso
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao import (
    AcompanhamentoIntimacaoIn, AcompanhamentoProcessoIn, Atividade, AtividadeIn, Certificado, CertificadoIn, Comentario,
    ComentarioEditarIn, ComentarioIn, Conclusao, ConclusaoIn, Contexto, Intimacao, IntimacaoIn, Obrigacao, ObrigacaoIn,
    Processo, ProcessoIn, Registros,
)
from app.security.gate import usuario_logado
from app.services import gestao_comentarios_service as comentarios
from app.services import gestao_service as svc
from app.services.gestao_comentarios_service import SemPermissao as SemPermissaoComentario
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao", tags=["gestao"])
# Annotated: o FastAPI copia o Path a cada rota (o mesmo Path como valor padrão ficaria preso ao 1º nome).
Id = Annotated[int, Path(ge=1)]


def _executa(fn, *args):
    try:
        return fn(*args)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SemPermissaoComentario as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# ---------------------------------------------------------------- leitura ----
@router.get("/contexto", response_model=ApiResponse[Contexto])
def contexto(db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.contexto(db, u))


@router.get("/registros", response_model=ApiResponse[Registros])
def registros(escopo: Literal["todos", "meus"] = Query("todos"), db: Session = Depends(get_db),
              u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.registros(db, u, escopo))


@router.get("/atividades/{aid}/conclusoes", response_model=ApiResponse[list[Conclusao]])
def conclusoes(aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.conclusoes, db, u, aid))


# ---------------------------------------------------------------- acompanhamento ----
@router.post("/atividades/{aid}/concluir", response_model=ApiResponse[Atividade])
def concluir(body: ConclusaoIn, aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.concluir, db, u, aid, body))


@router.post("/atividades/{aid}/desfazer", response_model=ApiResponse[Atividade])
def desfazer(aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.desfazer, db, u, aid))


@router.put("/processos/{pid}/acompanhamento", response_model=ApiResponse[Processo])
def acompanhar_processo(body: AcompanhamentoProcessoIn, pid: Id, db: Session = Depends(get_db),
                        u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.acompanhar_processo, db, u, pid, body))


@router.put("/intimacoes/{iid}/acompanhamento", response_model=ApiResponse[Intimacao])
def acompanhar_intimacao(body: AcompanhamentoIntimacaoIn, iid: Id, db: Session = Depends(get_db),
                         u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.acompanhar_intimacao, db, u, iid, body))


# ---------------------------------------------------------------- cadastros ----
@router.post("/obrigacoes", response_model=ApiResponse[Obrigacao], status_code=201)
def criar_obrigacao(body: ObrigacaoIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_obrigacao, db, None, body, svc.login(u)))


@router.put("/obrigacoes/{oid}", response_model=ApiResponse[Obrigacao])
def alterar_obrigacao(body: ObrigacaoIn, oid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_obrigacao, db, oid, body, svc.login(u)))


@router.delete("/obrigacoes/{oid}", response_model=ApiResponse[None])
def excluir_obrigacao(oid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_obrigacao, db, oid)
    return ApiResponse(data=None)


@router.post("/certificados", response_model=ApiResponse[Certificado], status_code=201)
def criar_certificado(body: CertificadoIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_certificado, db, None, body, svc.login(u)))


@router.put("/certificados/{cid}", response_model=ApiResponse[Certificado])
def alterar_certificado(body: CertificadoIn, cid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_certificado, db, cid, body, svc.login(u)))


@router.delete("/certificados/{cid}", response_model=ApiResponse[None])
def excluir_certificado(cid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir, db, GestaoCertificado, cid)
    return ApiResponse(data=None)


@router.post("/atividades", response_model=ApiResponse[Atividade], status_code=201)
def criar_atividade(body: AtividadeIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_atividade, db, None, body, svc.login(u)))


@router.put("/atividades/{aid}", response_model=ApiResponse[Atividade])
def alterar_atividade(body: AtividadeIn, aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_atividade, db, aid, body, svc.login(u)))


@router.delete("/atividades/{aid}", response_model=ApiResponse[None])
def excluir_atividade(aid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir, db, GestaoAtividade, aid)
    return ApiResponse(data=None)


@router.post("/processos", response_model=ApiResponse[Processo], status_code=201)
def criar_processo(body: ProcessoIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_processo, db, None, body, svc.login(u)))


@router.put("/processos/{pid}", response_model=ApiResponse[Processo])
def alterar_processo(body: ProcessoIn, pid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_processo, db, pid, body, svc.login(u)))


@router.delete("/processos/{pid}", response_model=ApiResponse[None])
def excluir_processo(pid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir, db, GestaoProcesso, pid)
    return ApiResponse(data=None)


@router.post("/intimacoes", response_model=ApiResponse[Intimacao], status_code=201)
def criar_intimacao(body: IntimacaoIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_intimacao, db, None, body, svc.login(u)))


@router.put("/intimacoes/{iid}", response_model=ApiResponse[Intimacao])
def alterar_intimacao(body: IntimacaoIn, iid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_intimacao, db, iid, body, svc.login(u)))


@router.delete("/intimacoes/{iid}", response_model=ApiResponse[None])
def excluir_intimacao(iid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir, db, GestaoIntimacao, iid)
    return ApiResponse(data=None)


# ---------------------------------------------------------------- comentários da atividade ----
def _visivel_atividade(db: Session, u: SessionUser, aid: int) -> None:
    svc._visivel(db, GestaoAtividade, aid, u)


@router.get("/atividades/{aid}/comentarios", response_model=ApiResponse[list[Comentario]])
def listar_comentarios_atividade(aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(_visivel_atividade, db, u, aid)
    return ApiResponse(data=comentarios.listar(db, u, "atividade", str(aid)))


@router.post("/atividades/{aid}/comentarios", response_model=ApiResponse[Comentario], status_code=201)
def criar_comentario_atividade(body: ComentarioIn, aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(_visivel_atividade, db, u, aid)
    return ApiResponse(data=_executa(comentarios.criar, db, u, "atividade", str(aid), body.texto, body.respostaA))


@router.put("/atividades/{aid}/comentarios/{cid}", response_model=ApiResponse[Comentario])
def editar_comentario_atividade(body: ComentarioEditarIn, aid: Id, cid: Id, db: Session = Depends(get_db),
                                 u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(comentarios.editar, db, u, cid, body.texto))


@router.delete("/atividades/{aid}/comentarios/{cid}", response_model=ApiResponse[None])
def excluir_comentario_atividade(aid: Id, cid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(comentarios.excluir, db, u, cid)
    return ApiResponse(data=None)
