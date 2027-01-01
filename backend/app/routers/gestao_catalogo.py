"""Planejamento de Atividades › Catálogo, Perfis e Exceções (gate + Central de Acesso). Contrato novo —
documentar em `docs/gestao-api.md` quando o módulo estabilizar.

  GET/POST  /api/gestao/atividades-modelo[/{id}]                 catálogo canônico de atividades
  GET       /api/gestao/atividades-modelo/{id}/pre-visualizar    prazo efetivo p/ uma empresa e competência
  GET/POST  /api/gestao/perfis[/{id}]                            perfis de empresa
  GET/PUT/DELETE /api/gestao/perfis/{id}/atividades[/{rid}]      vínculo perfil-atividade (com sobrescrita)
  GET /api/gestao/perfis/pendencias                              vínculos sugeridos por regime, não confirmados
  GET/POST/PUT/DELETE /api/gestao/empresas[/{eid}]               cadastro de empresas (grupo Focco + avulsas)
  GET/PUT/DELETE /api/gestao/empresas/{empresa}/perfis[/{rid}]   empresa ↔ perfil, com vigência
  PUT /api/gestao/empresas/{empresa}/perfis/{rid}/decisao        confirma ou rejeita um vínculo pendente
  GET/PUT/DELETE /api/gestao/empresas/{empresa}/excecoes[/{rid}] exceção pontual da empresa para uma atividade
  GET/PUT/DELETE /api/gestao/empresas/{empresa}/inscricoes[/{rid}] inscrição estadual por UF
  GET/PUT/DELETE /api/gestao/empresas/{empresa}/estabelecimentos[/{rid}] CNPJ completo por filial
  GET/PUT/DELETE /api/gestao/empresas/{empresa}/responsaveis[/{rid}]    responsável (pessoa) pela empresa, com vigência
  GET/PUT/DELETE /api/gestao/empresas/{empresa}/parametrizacao-tributaria[/{rid}] regime do MIT por ano
  GET/PUT/DELETE /api/gestao/codigos-receita[/{rid}]            catálogo global de código de receita esperado
  GET/PUT/DELETE /api/gestao/empresas/{empresa}/codigo-receita-excecoes[/{rid}] override pontual por tributo
  GET/PUT/DELETE /api/gestao/empresas/{empresa}/parcelamentos[/{rid}] parcelamento (total/mês inicial) por atividade
  GET/PUT/DELETE /api/gestao/prefeituras[/{rid}]                 catálogo global de prefeituras (checklist do ISS)
  GET/PUT /api/gestao/empresas/{empresa}/prefeituras             seleção de prefeituras da empresa + gera o checklist
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao import (
    EmpresaEstabelecimento,
    EmpresaEstabelecimentoIn,
    EmpresaGestao,
    EmpresaIn,
    EmpresaInscricao,
    EmpresaInscricaoIn,
)
from app.schemas_gestao_planejamento import (
    AtivModelo, AtivModeloIn, DecisaoPerfilIn, EmpresaExcecao, EmpresaExcecaoIn, EmpresaParcelamento,
    EmpresaParcelamentoIn, EmpresaPerfil, EmpresaPerfilIn, EmpresaPrefeiturasIn, EmpresaPrefeiturasResultado,
    Perfil, PerfilAtividade, PerfilAtividadeIn, PerfilIn, Prefeitura, PrefeituraIn, PreVisualizacaoOcorrencia,
)
from app.schemas_gestao_setor import EmpresaResponsavel, EmpresaResponsavelIn
from app.schemas_gestao_tributario import (
    CodigoReceita, CodigoReceitaIn, EmpresaCodigoReceitaExcecao, EmpresaCodigoReceitaExcecaoIn,
    ParametrizacaoTributaria, ParametrizacaoTributariaIn,
)
from app.security.gate import usuario_logado
from app.services import gestao_catalogo_service as svc
from app.services import gestao_empresas_service as emp_svc
from app.services import gestao_planejamento_service as plan_svc
from app.services import gestao_service as gs
from app.services import gestao_setor_service as setor_svc
from app.services import gestao_tributario_service as trib_svc
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao", tags=["gestao-catalogo"])
Id = Annotated[int, Path(ge=1)]
Empresa = Annotated[str, Path(pattern=r"^\d{1,20}$")]
Competencia = Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]


def _executa(fn, *args):
    try:
        return fn(*args)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# ---------------------------------------------------------------- catálogo ----
@router.get("/atividades-modelo", response_model=ApiResponse[list[AtivModelo]])
def listar_modelos(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_modelos(db))


@router.post("/atividades-modelo", response_model=ApiResponse[AtivModelo], status_code=201)
def criar_modelo(body: AtivModeloIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_modelo, db, None, body, gs.login(u)))


@router.put("/atividades-modelo/{mid}", response_model=ApiResponse[AtivModelo])
def alterar_modelo(body: AtivModeloIn, mid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_modelo, db, mid, body, gs.login(u)))


@router.delete("/atividades-modelo/{mid}", response_model=ApiResponse[None])
def excluir_modelo(mid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_modelo, db, mid)
    return ApiResponse(data=None)


@router.get("/atividades-modelo/{mid}/pre-visualizar", response_model=ApiResponse[PreVisualizacaoOcorrencia])
def pre_visualizar(mid: Id, empresa: Annotated[str, Query(pattern=r"^\d{1,20}$")], competencia: Competencia,
                   db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.pre_visualizar, db, mid, empresa, competencia))


# ---------------------------------------------------------------- perfis ----
@router.get("/perfis", response_model=ApiResponse[list[Perfil]])
def listar_perfis(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_perfis(db))


@router.post("/perfis", response_model=ApiResponse[Perfil], status_code=201)
def criar_perfil(body: PerfilIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_perfil, db, None, body, gs.login(u)))


@router.put("/perfis/{pid}", response_model=ApiResponse[Perfil])
def alterar_perfil(body: PerfilIn, pid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_perfil, db, pid, body, gs.login(u)))


@router.delete("/perfis/{pid}", response_model=ApiResponse[None])
def excluir_perfil(pid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_perfil, db, pid)
    return ApiResponse(data=None)


@router.get("/perfis/{pid}/atividades", response_model=ApiResponse[list[PerfilAtividade]])
def listar_perfil_atividades(pid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.listar_perfil_atividades, db, pid))


@router.put("/perfis/{pid}/atividades", response_model=ApiResponse[list[PerfilAtividade]])
def gravar_perfil_atividade(body: PerfilAtividadeIn, pid: Id, db: Session = Depends(get_db),
                            u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_perfil_atividade, db, pid, body, gs.login(u)))


@router.delete("/perfis/{pid}/atividades/{rid}", response_model=ApiResponse[list[PerfilAtividade]])
def excluir_perfil_atividade(pid: Id, rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_perfil_atividade, db, pid, rid))


@router.get("/perfis/pendencias", response_model=ApiResponse[list[EmpresaPerfil]])
def listar_pendencias(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    """Vínculos sugeridos pela sincronização automática de regime, aguardando confirmação do gestor."""
    return ApiResponse(data=svc.listar_pendencias(db))


# ---------------------------------------------------------------- empresas (cadastro) ----
@router.get("/empresas", response_model=ApiResponse[list[EmpresaGestao]])
def listar_empresas(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=emp_svc.listar(db))


@router.post("/empresas", response_model=ApiResponse[EmpresaGestao], status_code=201)
def criar_empresa(body: EmpresaIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(emp_svc.gravar, db, None, body, gs.login(u)))


@router.put("/empresas/{eid}", response_model=ApiResponse[EmpresaGestao])
def alterar_empresa(body: EmpresaIn, eid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(emp_svc.gravar, db, eid, body, gs.login(u)))


@router.delete("/empresas/{eid}", response_model=ApiResponse[None])
def excluir_empresa(eid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(emp_svc.excluir, db, eid)
    return ApiResponse(data=None)


# ---------------------------------------------------------------- empresa: perfis e exceções ----
@router.get("/empresas/{empresa}/perfis", response_model=ApiResponse[list[EmpresaPerfil]])
def listar_empresa_perfis(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_empresa_perfis(db, empresa))


@router.put("/empresas/{empresa}/perfis", response_model=ApiResponse[list[EmpresaPerfil]])
def gravar_empresa_perfil(body: EmpresaPerfilIn, empresa: Empresa, db: Session = Depends(get_db),
                          u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_empresa_perfil, db, empresa, body, gs.login(u)))


@router.delete("/empresas/{empresa}/perfis/{rid}", response_model=ApiResponse[list[EmpresaPerfil]])
def excluir_empresa_perfil(empresa: Empresa, rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_empresa_perfil, db, empresa, rid))


@router.put("/empresas/{empresa}/perfis/{rid}/decisao", response_model=ApiResponse[list[EmpresaPerfil]])
def decidir_pendencia(body: DecisaoPerfilIn, empresa: Empresa, rid: Id, db: Session = Depends(get_db),
                      u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.decidir_pendencia, db, empresa, rid, body.status, gs.login(u)))


@router.get("/empresas/{empresa}/excecoes", response_model=ApiResponse[list[EmpresaExcecao]])
def listar_empresa_excecoes(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_empresa_excecoes(db, empresa))


@router.put("/empresas/{empresa}/excecoes", response_model=ApiResponse[list[EmpresaExcecao]])
def gravar_empresa_excecao(body: EmpresaExcecaoIn, empresa: Empresa, db: Session = Depends(get_db),
                          u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_empresa_excecao, db, empresa, body, gs.login(u)))


@router.delete("/empresas/{empresa}/excecoes/{rid}", response_model=ApiResponse[list[EmpresaExcecao]])
def excluir_empresa_excecao(empresa: Empresa, rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_empresa_excecao, db, empresa, rid))


@router.get("/empresas/{empresa}/inscricoes", response_model=ApiResponse[list[EmpresaInscricao]])
def listar_empresa_inscricoes(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=emp_svc.listar_inscricoes(db, empresa))


@router.put("/empresas/{empresa}/inscricoes", response_model=ApiResponse[list[EmpresaInscricao]])
def gravar_empresa_inscricao(body: EmpresaInscricaoIn, empresa: Empresa, db: Session = Depends(get_db),
                             u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(emp_svc.gravar_inscricao, db, empresa, body, gs.login(u)))


@router.delete("/empresas/{empresa}/inscricoes/{rid}", response_model=ApiResponse[list[EmpresaInscricao]])
def excluir_empresa_inscricao(empresa: Empresa, rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(emp_svc.excluir_inscricao, db, empresa, rid))


@router.get("/empresas/{empresa}/estabelecimentos", response_model=ApiResponse[list[EmpresaEstabelecimento]])
def listar_empresa_estabelecimentos(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=emp_svc.listar_estabelecimentos(db, empresa))


@router.put("/empresas/{empresa}/estabelecimentos", response_model=ApiResponse[list[EmpresaEstabelecimento]])
def gravar_empresa_estabelecimento(body: EmpresaEstabelecimentoIn, empresa: Empresa, db: Session = Depends(get_db),
                                   u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(emp_svc.gravar_estabelecimento, db, empresa, body, gs.login(u)))


@router.delete("/empresas/{empresa}/estabelecimentos/{rid}", response_model=ApiResponse[list[EmpresaEstabelecimento]])
def excluir_empresa_estabelecimento(empresa: Empresa, rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(emp_svc.excluir_estabelecimento, db, empresa, rid))


@router.get("/empresas/{empresa}/responsaveis", response_model=ApiResponse[list[EmpresaResponsavel]])
def listar_empresa_responsaveis(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=setor_svc.listar_responsaveis_empresa(db, empresa))


@router.put("/empresas/{empresa}/responsaveis", response_model=ApiResponse[list[EmpresaResponsavel]])
def gravar_empresa_responsavel(body: EmpresaResponsavelIn, empresa: Empresa, db: Session = Depends(get_db),
                               u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(setor_svc.gravar_responsavel_empresa, db, empresa, body, gs.login(u)))


@router.delete("/empresas/{empresa}/responsaveis/{rid}", response_model=ApiResponse[list[EmpresaResponsavel]])
def excluir_empresa_responsavel(empresa: Empresa, rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(setor_svc.excluir_responsavel_empresa, db, empresa, rid))


@router.get("/empresas/{empresa}/parametrizacao-tributaria", response_model=ApiResponse[list[ParametrizacaoTributaria]])
def listar_parametrizacoes(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=trib_svc.listar_parametrizacoes(db, empresa))


@router.put("/empresas/{empresa}/parametrizacao-tributaria", response_model=ApiResponse[list[ParametrizacaoTributaria]])
def gravar_parametrizacao(body: ParametrizacaoTributariaIn, empresa: Empresa, db: Session = Depends(get_db),
                           u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(trib_svc.gravar_parametrizacao, db, empresa, body, gs.login(u)))


@router.delete("/empresas/{empresa}/parametrizacao-tributaria/{rid}",
               response_model=ApiResponse[list[ParametrizacaoTributaria]])
def excluir_parametrizacao(empresa: Empresa, rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(trib_svc.excluir_parametrizacao, db, empresa, rid))


@router.get("/codigos-receita", response_model=ApiResponse[list[CodigoReceita]])
def listar_codigos_receita(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=trib_svc.listar_codigos_receita(db))


@router.put("/codigos-receita/{rid}", response_model=ApiResponse[list[CodigoReceita]])
def gravar_codigo_receita(body: CodigoReceitaIn, rid: int = Path(ge=0), db: Session = Depends(get_db),
                           u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(trib_svc.gravar_codigo_receita, db, rid, body, gs.login(u)))


@router.delete("/codigos-receita/{rid}", response_model=ApiResponse[list[CodigoReceita]])
def excluir_codigo_receita(rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(trib_svc.excluir_codigo_receita, db, rid))


@router.get("/empresas/{empresa}/codigo-receita-excecoes", response_model=ApiResponse[list[EmpresaCodigoReceitaExcecao]])
def listar_excecoes_codigo_receita(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=trib_svc.listar_excecoes_codigo_receita(db, empresa))


@router.put("/empresas/{empresa}/codigo-receita-excecoes", response_model=ApiResponse[list[EmpresaCodigoReceitaExcecao]])
def gravar_excecao_codigo_receita(body: EmpresaCodigoReceitaExcecaoIn, empresa: Empresa,
                                   db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(trib_svc.gravar_excecao_codigo_receita, db, empresa, body, gs.login(u)))


@router.delete("/empresas/{empresa}/codigo-receita-excecoes/{rid}",
               response_model=ApiResponse[list[EmpresaCodigoReceitaExcecao]])
def excluir_excecao_codigo_receita(empresa: Empresa, rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(trib_svc.excluir_excecao_codigo_receita, db, empresa, rid))


@router.get("/empresas/{empresa}/parcelamentos", response_model=ApiResponse[list[EmpresaParcelamento]])
def listar_empresa_parcelamentos(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_empresa_parcelamentos(db, empresa))


@router.put("/empresas/{empresa}/parcelamentos", response_model=ApiResponse[list[EmpresaParcelamento]])
def gravar_empresa_parcelamento(body: EmpresaParcelamentoIn, empresa: Empresa, db: Session = Depends(get_db),
                                u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_empresa_parcelamento, db, empresa, body, gs.login(u)))


@router.delete("/empresas/{empresa}/parcelamentos/{rid}", response_model=ApiResponse[list[EmpresaParcelamento]])
def excluir_empresa_parcelamento(empresa: Empresa, rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_empresa_parcelamento, db, empresa, rid))


@router.get("/prefeituras", response_model=ApiResponse[list[Prefeitura]])
def listar_prefeituras(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_prefeituras(db))


@router.put("/prefeituras/{rid}", response_model=ApiResponse[list[Prefeitura]])
def gravar_prefeitura(body: PrefeituraIn, rid: int = Path(ge=0), db: Session = Depends(get_db),
                       u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_prefeitura, db, rid, body, gs.login(u)))


@router.delete("/prefeituras/{rid}", response_model=ApiResponse[list[Prefeitura]])
def excluir_prefeitura(rid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.excluir_prefeitura, db, rid))


@router.get("/empresas/{empresa}/prefeituras", response_model=ApiResponse[list[int]])
def listar_empresa_prefeituras(empresa: Empresa, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=plan_svc.listar_prefeituras_empresa(db, empresa))


@router.put("/empresas/{empresa}/prefeituras", response_model=ApiResponse[EmpresaPrefeiturasResultado])
def gravar_empresa_prefeituras(body: EmpresaPrefeiturasIn, empresa: Empresa, db: Session = Depends(get_db),
                                _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(plan_svc.gravar_e_gerar_prefeituras_empresa, db, empresa, body.prefeituraIds, body.competencia))
