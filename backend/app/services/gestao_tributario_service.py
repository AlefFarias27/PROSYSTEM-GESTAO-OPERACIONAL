"""Parametrização tributária por empresa e exercício (regime cadastrado, comparado com o que o MIT declara)
e o catálogo de código de receita esperado por tributo/regime (checagem secundária do motor de validação) —
CRUD simples, mesmo molde de `gestao_empresas_service`/`gestao_catalogo_service`.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gestao import GestaoEmpresa
from app.models.gestao_tributario import (
    GestaoCodigoReceita, GestaoEmpresaCodigoReceitaExcecao, GestaoEmpresaParametrizacaoTributaria,
)
from app.schemas_gestao_tributario import (
    CodigoReceita, CodigoReceitaIn, EmpresaCodigoReceitaExcecao, EmpresaCodigoReceitaExcecaoIn,
    ParametrizacaoTributaria, ParametrizacaoTributariaIn,
)
from app.services.gestao_service import NaoEncontrado, RegraGestao


def _nome_empresa(db: Session, chave: str, atual: str = "") -> str:
    from app.services import gestao_empresas_service as emp_svc
    return next((e.nome for e in emp_svc.listar(db) if e.chave == chave), atual or f"Empresa {chave}")


# ---------------------------------------------------------------- parametrização por empresa/ano ----
def _parametrizacao_out(r: GestaoEmpresaParametrizacaoTributaria) -> ParametrizacaoTributaria:
    return ParametrizacaoTributaria(
        id=r.id, empresa=r.empresa, empresaNome=r.empresa_nome, cnpj=r.cnpj, anoCalendario=r.ano_calendario,
        tributacaoLucro=r.tributacao_lucro, enquadramentoLucroReal=r.enquadramento_lucro_real,
        regimePisCofins=r.regime_pis_cofins, vigenciaInicio=r.vigencia_inicio, vigenciaFim=r.vigencia_fim,
        observacoes=r.observacoes,
    )


def listar_parametrizacoes(db: Session, empresa: str) -> list[ParametrizacaoTributaria]:
    q = select(GestaoEmpresaParametrizacaoTributaria).where(
        GestaoEmpresaParametrizacaoTributaria.empresa == empresa,
    ).order_by(GestaoEmpresaParametrizacaoTributaria.vigencia_inicio.desc())
    return [_parametrizacao_out(r) for r in db.execute(q).scalars()]


def gravar_parametrizacao(
    db: Session, empresa: str, body: ParametrizacaoTributariaIn, usuario: str,
) -> list[ParametrizacaoTributaria]:
    """Histórico por vigência: só é permitido editar a linha que ainda está vigente (sem `vigenciaFim`) —
    mudança de regime nunca reescreve um exercício já fechado, só fecha a vigência atual (dá `PUT` nela com
    `vigenciaFim`) e cria uma linha nova (`vigenciaInicio` diferente). Upsert pela chave natural
    (empresa + vigenciaInicio), igual `gestao_catalogo_service.gravar_empresa_excecao`."""
    r = db.execute(select(GestaoEmpresaParametrizacaoTributaria).where(
        GestaoEmpresaParametrizacaoTributaria.empresa == empresa,
        GestaoEmpresaParametrizacaoTributaria.vigencia_inicio == body.vigenciaInicio,
    )).scalars().first()
    if r is not None and r.vigencia_fim:
        raise RegraGestao("Esta vigência já está encerrada — não dá para editar, só criar uma nova.")
    if r is None:
        r = GestaoEmpresaParametrizacaoTributaria(empresa=empresa, vigencia_inicio=body.vigenciaInicio)
        db.add(r)
    empresa_cad = db.execute(select(GestaoEmpresa).where(GestaoEmpresa.chave == empresa)).scalars().first()
    r.empresa_nome = _nome_empresa(db, empresa, r.empresa_nome)
    r.cnpj = empresa_cad.cnpj if empresa_cad else r.cnpj
    r.ano_calendario = body.anoCalendario
    r.tributacao_lucro = body.tributacaoLucro
    r.enquadramento_lucro_real = body.enquadramentoLucroReal
    r.regime_pis_cofins = body.regimePisCofins
    r.vigencia_fim = body.vigenciaFim
    r.observacoes = body.observacoes
    r.alterado_por = usuario
    db.commit()
    return listar_parametrizacoes(db, empresa)


def excluir_parametrizacao(db: Session, empresa: str, rid: int) -> list[ParametrizacaoTributaria]:
    r = db.get(GestaoEmpresaParametrizacaoTributaria, rid)
    if r is None or r.empresa != empresa:
        raise NaoEncontrado("Parametrização tributária não encontrada.")
    db.delete(r)
    db.commit()
    return listar_parametrizacoes(db, empresa)


def resolver_parametrizacao_vigente(
    db: Session, empresa: str, competencia: str,
) -> GestaoEmpresaParametrizacaoTributaria | None:
    """Nunca cai para outro ano — regra de segurança explícita (não usar a parametrização de um exercício
    para validar outro)."""
    ano = int(competencia[:4])
    q = select(GestaoEmpresaParametrizacaoTributaria).where(
        GestaoEmpresaParametrizacaoTributaria.empresa == empresa,
        GestaoEmpresaParametrizacaoTributaria.ano_calendario == ano,
        GestaoEmpresaParametrizacaoTributaria.vigencia_inicio <= competencia,
    ).order_by(GestaoEmpresaParametrizacaoTributaria.vigencia_inicio.desc())
    for r in db.execute(q).scalars():
        if not r.vigencia_fim or r.vigencia_fim >= competencia:
            return r
    return None


# ---------------------------------------------------------------- catálogo global de código de receita ----
def _codigo_out(r: GestaoCodigoReceita) -> CodigoReceita:
    return CodigoReceita(
        id=r.id, tributo=r.tributo, tributacaoLucro=r.tributacao_lucro,
        enquadramentoLucroReal=r.enquadramento_lucro_real, momentoApuracao=r.momento_apuracao,
        regimePisCofins=r.regime_pis_cofins, codigo=r.codigo, vigenciaInicio=r.vigencia_inicio,
        vigenciaFim=r.vigencia_fim, ativo=r.ativo,
    )


def listar_codigos_receita(db: Session) -> list[CodigoReceita]:
    q = select(GestaoCodigoReceita).order_by(GestaoCodigoReceita.tributo, GestaoCodigoReceita.id)
    return [_codigo_out(r) for r in db.execute(q).scalars()]


def gravar_codigo_receita(db: Session, rid: int, body: CodigoReceitaIn, usuario: str) -> list[CodigoReceita]:
    r = db.get(GestaoCodigoReceita, rid) if rid else None
    if rid and r is None:
        raise NaoEncontrado("Código de receita não encontrado.")
    if r is None:
        r = GestaoCodigoReceita(tributo=body.tributo)
        db.add(r)
    r.tributacao_lucro = body.tributacaoLucro
    r.enquadramento_lucro_real = body.enquadramentoLucroReal
    r.momento_apuracao = body.momentoApuracao
    r.regime_pis_cofins = body.regimePisCofins
    r.codigo = body.codigo
    r.vigencia_inicio = body.vigenciaInicio or "2025-01"
    r.vigencia_fim = body.vigenciaFim
    r.ativo = body.ativo
    r.alterado_por = usuario
    db.commit()
    return listar_codigos_receita(db)


def excluir_codigo_receita(db: Session, rid: int) -> list[CodigoReceita]:
    r = db.get(GestaoCodigoReceita, rid)
    if r is None:
        raise NaoEncontrado("Código de receita não encontrado.")
    db.delete(r)
    db.commit()
    return listar_codigos_receita(db)


# ---------------------------------------------------------------- exceção de código de receita por empresa ----
def _excecao_out(r: GestaoEmpresaCodigoReceitaExcecao) -> EmpresaCodigoReceitaExcecao:
    return EmpresaCodigoReceitaExcecao(
        id=r.id, empresa=r.empresa, empresaNome=r.empresa_nome, tributo=r.tributo, codigo=r.codigo,
        vigenciaInicio=r.vigencia_inicio, vigenciaFim=r.vigencia_fim, motivo=r.motivo,
    )


def listar_excecoes_codigo_receita(db: Session, empresa: str) -> list[EmpresaCodigoReceitaExcecao]:
    q = select(GestaoEmpresaCodigoReceitaExcecao).where(
        GestaoEmpresaCodigoReceitaExcecao.empresa == empresa,
    ).order_by(GestaoEmpresaCodigoReceitaExcecao.tributo)
    return [_excecao_out(r) for r in db.execute(q).scalars()]


def gravar_excecao_codigo_receita(
    db: Session, empresa: str, body: EmpresaCodigoReceitaExcecaoIn, usuario: str,
) -> list[EmpresaCodigoReceitaExcecao]:
    """Upsert pela chave natural (empresa + tributo + vigenciaInicio) — mesmo espírito de
    `gestao_catalogo_service.gravar_empresa_excecao`."""
    r = db.execute(select(GestaoEmpresaCodigoReceitaExcecao).where(
        GestaoEmpresaCodigoReceitaExcecao.empresa == empresa,
        GestaoEmpresaCodigoReceitaExcecao.tributo == body.tributo,
        GestaoEmpresaCodigoReceitaExcecao.vigencia_inicio == body.vigenciaInicio,
    )).scalars().first()
    if r is None:
        r = GestaoEmpresaCodigoReceitaExcecao(
            empresa=empresa, tributo=body.tributo, vigencia_inicio=body.vigenciaInicio)
        db.add(r)
    r.empresa_nome = _nome_empresa(db, empresa, r.empresa_nome)
    r.codigo = body.codigo
    r.vigencia_fim = body.vigenciaFim
    r.motivo = body.motivo
    r.alterado_por = usuario
    db.commit()
    return listar_excecoes_codigo_receita(db, empresa)


def excluir_excecao_codigo_receita(db: Session, empresa: str, rid: int) -> list[EmpresaCodigoReceitaExcecao]:
    r = db.get(GestaoEmpresaCodigoReceitaExcecao, rid)
    if r is None or r.empresa != empresa:
        raise NaoEncontrado("Exceção de código de receita não encontrada.")
    db.delete(r)
    db.commit()
    return listar_excecoes_codigo_receita(db, empresa)
