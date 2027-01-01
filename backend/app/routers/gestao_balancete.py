"""Rotas do fechamento do balancete na Gestão Operacional (gate + Central de Acesso). Contrato: docs/gestao-api.md.

  GET    /api/gestao/balancete?empresa=&competencia=&escopo=   árvore do plano com prazo, responsável e situação
  PUT    /api/gestao/balancete/situacao                        marca OK / em andamento / não se aplica (ou limpa)
  GET    /api/gestao/balancete/resumo?competencia=&escopo=     contagens por empresa e responsável (visão geral)
  GET    /api/gestao/balancete/regras                          prazos e responsáveis com vigência, calendários
  PUT    /api/gestao/balancete/prazos · DELETE /prazos/{id}               prazo geral ou de uma conta (gestor)
  PUT    /api/gestao/balancete/responsaveis · DELETE /responsaveis/{id}   responsável por conta/empresa (gestor)
  DELETE /api/gestao/balancete/regras/{competencia}             apaga de uma vez os prazos e responsáveis
                                                                 cadastrados exatamente nesta competência
  POST   /api/gestao/balancete/competencias/{competencia}/ocultar  esconde a competência (árvore/resumo/visão
                                                                    geral mostram vazio; nada é apagado)
  POST   /api/gestao/balancete/competencias/{competencia}/gerar    desfaz ocultar — tudo volta a aparecer
  GET    /api/gestao/balancete/comentarios?empresa=&competencia=&conta=    comentários da conta no mês
  POST   /api/gestao/balancete/comentarios                                novo comentário (ou resposta a outro)
  PUT/DELETE /api/gestao/balancete/comentarios/{id}                       editar (autor) / excluir (autor/gestor)
"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.gestao import GestaoBalPrazo, GestaoBalResponsavel
from app.routers.focco_http import chamar_focco
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao import (
    Balancete, Comentario, ComentarioBalanceteIn, ComentarioEditarIn, ContaBalancete, MarcaBalanceteIn, PrazoBalancete,
    PrazoBalanceteIn, RegrasBalancete, RegrasExclusaoResultado, ResponsavelBalancete, ResponsavelBalanceteIn,
    ResumoBalancete,
)
from app.security.gate import usuario_logado
from app.services import gestao_balancete_service as bal
from app.services import gestao_comentarios_service as comentarios
from app.services import gestao_service as gs
from app.services.gestao_balancete_service import SemPermissao
from app.services.gestao_comentarios_service import SemPermissao as SemPermissaoComentario
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao/balancete", tags=["gestao"])
Id = Annotated[int, Path(ge=1)]
# Competência AAAA-MM com ano de 1900 a 2199.
COMPETENCIA = r"^(19|20|21)\d{2}-(0[1-9]|1[0-2])$"
CompetenciaPath = Annotated[str, Path(pattern=COMPETENCIA)]


def _executa(fn, *args):
    try:
        return fn(*args)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (SemPermissao, SemPermissaoComentario) as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("", response_model=ApiResponse[Balancete])
def balancete(empresa: str = Query(..., pattern=r"^\d{1,20}$"), competencia: str = Query(..., pattern=COMPETENCIA),
              escopo: Literal["todos", "meus"] = Query("todos"), db: Session = Depends(get_db),
              u: SessionUser = Depends(usuario_logado)):
    nos = chamar_focco(bal.plano_empresa, empresa)
    return ApiResponse(data=bal.balancete(db, u, empresa, competencia, escopo, nos))


@router.put("/situacao", response_model=ApiResponse[ContaBalancete])
def marcar(body: MarcaBalanceteIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    nos = chamar_focco(bal.plano_empresa, body.empresa)
    return ApiResponse(data=_executa(bal.marcar, db, u, body, nos))


@router.get("/resumo", response_model=ApiResponse[ResumoBalancete])
def resumo(competencia: str = Query(..., pattern=COMPETENCIA), escopo: Literal["todos", "meus"] = Query("todos"),
           db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=bal.resumo(db, u, competencia, escopo))


@router.get("/regras", response_model=ApiResponse[RegrasBalancete])
def regras(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=bal.regras(db))


@router.put("/prazos", response_model=ApiResponse[PrazoBalancete])
def gravar_prazo(body: PrazoBalanceteIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(bal.gravar_prazo, db, body, gs.login(u)))


@router.delete("/prazos/{rid}", response_model=ApiResponse[None])
def excluir_prazo(rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(bal.excluir_regra, db, GestaoBalPrazo, rid)
    return ApiResponse(data=None)


@router.put("/responsaveis", response_model=ApiResponse[ResponsavelBalancete])
def gravar_responsavel(body: ResponsavelBalanceteIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(bal.gravar_responsavel, db, body, gs.login(u)))


@router.delete("/responsaveis/{rid}", response_model=ApiResponse[None])
def excluir_responsavel(rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(bal.excluir_regra, db, GestaoBalResponsavel, rid)
    return ApiResponse(data=None)


@router.delete("/regras/{competencia}", response_model=ApiResponse[RegrasExclusaoResultado])
def excluir_regras_competencia(competencia: CompetenciaPath, db: Session = Depends(get_db),
                                _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=bal.excluir_regras_da_competencia(db, competencia))


@router.post("/competencias/{competencia}/ocultar", response_model=ApiResponse[None])
def ocultar_competencia(competencia: CompetenciaPath, db: Session = Depends(get_db),
                         u: SessionUser = Depends(usuario_logado)):
    bal.ocultar_competencia(db, competencia, gs.login(u))
    return ApiResponse(data=None)


@router.post("/competencias/{competencia}/gerar", response_model=ApiResponse[None])
def gerar_competencia(competencia: CompetenciaPath, db: Session = Depends(get_db),
                       _u: SessionUser = Depends(usuario_logado)):
    bal.gerar_competencia(db, competencia)
    return ApiResponse(data=None)


@router.get("/comentarios", response_model=ApiResponse[list[Comentario]])
def listar_comentarios(empresa: str = Query(..., pattern=r"^\d{1,20}$"), competencia: str = Query(..., pattern=COMPETENCIA),
                        conta: str = Query(..., pattern=r"^\d{1,20}$"), db: Session = Depends(get_db),
                        u: SessionUser = Depends(usuario_logado)):
    chave = bal.chave_comentario(empresa, competencia, conta)
    return ApiResponse(data=comentarios.listar(db, u, "balancete", chave))


@router.post("/comentarios", response_model=ApiResponse[Comentario], status_code=201)
def criar_comentario(body: ComentarioBalanceteIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    chave = bal.chave_comentario(body.empresa, body.competencia, body.conta)
    return ApiResponse(data=_executa(comentarios.criar, db, u, "balancete", chave, body.texto, body.respostaA))


@router.put("/comentarios/{cid}", response_model=ApiResponse[Comentario])
def editar_comentario(cid: Id, body: ComentarioEditarIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(comentarios.editar, db, u, cid, body.texto))


@router.delete("/comentarios/{cid}", response_model=ApiResponse[None])
def excluir_comentario(cid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(comentarios.excluir, db, u, cid)
    return ApiResponse(data=None)
