"""Planejamento de Atividades › Catálogo, Perfis e Exceções (Fase 1). CRUD do catálogo canônico de atividades,
dos perfis de empresa e das exceções pontuais, mais a resolução da hierarquia modelo → perfil → empresa
(herança de campo não sobrescrito, com sinalização de conflito quando dois perfis vigentes de uma mesma
empresa divergem sem uma exceção que desempate) e a pré-visualização do motor de vencimento.

Quem cadastra: gestor (`gestao_service.eh_gestor`), mesma régua do resto da Gestão Operacional.
"""
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gestao import GestaoCalendario, GestaoCalendarioDia
from app.models.gestao_planejamento import (
    GestaoAtivChecklistItem, GestaoAtivDependencia, GestaoAtivModelo, GestaoEmpresaAtivExcecao, GestaoEmpresaParcelamento,
    GestaoEmpresaPerfil, GestaoPerfil, GestaoPerfilAtividade, GestaoPrefeitura,
)
from app.schemas_gestao_planejamento import (
    AtivModelo, AtivModeloIn, ChecklistItem, ConflitoRegra, EmpresaExcecao, EmpresaExcecaoIn, EmpresaParcelamento,
    EmpresaParcelamentoIn, EmpresaPerfil, EmpresaPerfilIn, Perfil, PerfilAtividade, PerfilAtividadeIn, PerfilIn,
    Prefeitura, PrefeituraIn, PreVisualizacaoOcorrencia, RegraDerivadoDoLegal, RegraDiaFixoMes, RegraDiaSemanaOcorrencia,
    RegraDiaUtilMes, RegraOffsetDias, RegraSemPrazo, RegraVencimento, SobrescritaAtividade,
)
from app.services import vencimento_service as venc
from app.services.gestao_service import NaoEncontrado, RegraGestao, responsavel_ativo

def _slug_unico(db: Session, model, campo_codigo, nome: str, maxlen: int = 40) -> str:
    """Código gerado a partir do nome (mesmo padrão de `gestao_calendario_service._slug`) — ninguém digita um
    código: a atividade/perfil só tem nome; o código é só uma referência técnica estável e única."""
    base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFD", nome).encode("ascii", "ignore").decode().lower())
    base = base.strip("-")[:maxlen] or "item"
    candidato, n = base, 2
    while db.execute(select(model).where(campo_codigo == candidato)).scalars().first() is not None:
        candidato = f"{base}-{n}"[:maxlen]
        n += 1
    return candidato


_CAMPOS_SOBRESCRITA = (
    "aplicavel", "periodicidade", "regraInterna", "regraLegal", "deslocamentoMesLegal", "deslocamentoMesInterno",
    "calendarioInternoId", "calendarioLegalId", "responsavelPadrao", "revisorPadrao", "revisaoObrigatoria",
    "evidenciaObrigatoria",
)


# ---------------------------------------------------------------- (de)serialização da regra ----
def _regra_dump(regra: RegraVencimento | None) -> str | None:
    return None if regra is None else regra.model_dump_json()


_REGRA_POR_TIPO = {
    "dia_fixo_mes": RegraDiaFixoMes, "dia_util_mes": RegraDiaUtilMes, "dia_semana_ocorrencia": RegraDiaSemanaOcorrencia,
    "offset_dias": RegraOffsetDias, "derivado_do_legal": RegraDerivadoDoLegal, "nenhum": RegraSemPrazo,
}


def _regra_load(bruto: str | None) -> RegraVencimento | None:
    if bruto is None:
        return None
    d = json.loads(bruto)
    return _REGRA_POR_TIPO[d["tipo"]].model_validate(d)


def _regra_motor(regra: RegraVencimento | None):
    """Converte o schema Pydantic no dataclass do motor (`vencimento_service`)."""
    if regra is None or isinstance(regra, RegraSemPrazo):
        return venc.SemPrazo() if isinstance(regra, RegraSemPrazo) else None
    if isinstance(regra, RegraDiaFixoMes):
        return venc.DiaFixoMes(dia=regra.dia, dia_inexistente=regra.diaInexistente, ajuste=regra.ajuste)
    if isinstance(regra, RegraDiaUtilMes):
        return venc.DiaUtilMes(n=regra.n, a_partir_do=regra.aPartirDo)
    if isinstance(regra, RegraDiaSemanaOcorrencia):
        return venc.DiaSemanaOcorrencia(dia_semana=regra.diaSemana, ocorrencia=regra.ocorrencia, ajuste=regra.ajuste)
    if isinstance(regra, RegraOffsetDias):
        return venc.OffsetDias(quantidade=regra.quantidade, unidade=regra.unidade, direcao=regra.direcao,
                                referencia=regra.referencia, ajuste=regra.ajuste)
    if isinstance(regra, RegraDerivadoDoLegal):
        return venc.DerivadoDoLegal(quantidade=regra.quantidade, unidade=regra.unidade, ajuste=regra.ajuste)
    raise RegraGestao(f"Tipo de regra desconhecido: {regra!r}")


# ---------------------------------------------------------------- catálogo (AtivModelo) ----
def _checklist_out(db: Session, modelo_id: int) -> list[ChecklistItem]:
    q = select(GestaoAtivChecklistItem).where(GestaoAtivChecklistItem.modelo_id == modelo_id).order_by(GestaoAtivChecklistItem.ordem)
    return [ChecklistItem(id=i.id, ordem=i.ordem, texto=i.texto, obrigatorio=i.obrigatorio) for i in db.execute(q).scalars()]


def _dependencias_out(db: Session, modelo_id: int) -> list[int]:
    q = select(GestaoAtivDependencia.depende_de_modelo_id).where(GestaoAtivDependencia.modelo_id == modelo_id)
    return list(db.execute(q).scalars())


def _iso(dt) -> str | None:
    if dt is None:
        return None
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z") if dt.tzinfo else dt.isoformat(timespec="seconds") + "Z"


def _modelo_out(db: Session, m: GestaoAtivModelo) -> AtivModelo:
    return AtivModelo(
        id=m.id, codigo=m.codigo, nome=m.nome, descricao=m.descricao, departamento=m.departamento, tipo=m.tipo,
        periodicidade=m.periodicidade, regraInterna=_regra_load(m.regra_interna_json), regraLegal=_regra_load(m.regra_legal_json),
        deslocamentoMesLegal=m.deslocamento_mes_legal, deslocamentoMesInterno=m.deslocamento_mes_interno,
        calendarioInternoId=m.calendario_interno_id, calendarioLegalId=m.calendario_legal_id,
        responsavelPadrao=m.responsavel_padrao, revisorPadrao=m.revisor_padrao, revisaoObrigatoria=m.revisao_obrigatoria,
        evidenciaObrigatoria=m.evidencia_obrigatoria, porEstabelecimento=m.por_estabelecimento,
        checklistPrefeituras=m.checklist_prefeituras,
        referenciaNormativa=m.referencia_normativa,
        vinculoModuloLegado=m.vinculo_modulo_legado, vigenciaInicio=m.vigencia_inicio, vigenciaFim=m.vigencia_fim,
        ativo=m.ativo, checklist=_checklist_out(db, m.id), dependencias=_dependencias_out(db, m.id),
        alteradoEm=_iso(m.alterado_em), alteradoPor=m.alterado_por,
    )


def listar_modelos(db: Session) -> list[AtivModelo]:
    return [_modelo_out(db, m) for m in db.execute(select(GestaoAtivModelo).order_by(GestaoAtivModelo.nome)).scalars()]


def _obter_modelo(db: Session, mid: int) -> GestaoAtivModelo:
    m = db.get(GestaoAtivModelo, mid)
    if m is None:
        raise NaoEncontrado("Atividade do catálogo não encontrada.")
    return m


def _validar_calendario(db: Session, cid: str | None) -> None:
    if cid and db.get(GestaoCalendario, cid) is None:
        raise RegraGestao(f"Calendário «{cid}» não encontrado.")


def _validar_sem_ciclo(db: Session, modelo_id: int | None, dependencias: list[int]) -> None:
    """DFS a partir de cada predecessora proposta: se alguma alcançar de volta `modelo_id`, é ciclo."""
    grafo: dict[int, list[int]] = {}
    for dep in db.execute(select(GestaoAtivDependencia)).scalars():
        grafo.setdefault(dep.modelo_id, []).append(dep.depende_de_modelo_id)
    if modelo_id is not None:
        grafo[modelo_id] = list(dependencias)
    for alvo in dependencias:
        pilha, visitados = [alvo], set()
        while pilha:
            atual = pilha.pop()
            if atual == modelo_id:
                raise RegraGestao("Essa dependência cria um ciclo entre atividades.")
            if atual in visitados:
                continue
            visitados.add(atual)
            pilha.extend(grafo.get(atual, []))


def gravar_modelo(db: Session, mid: int | None, body: AtivModeloIn, usuario: str) -> AtivModelo:
    _validar_calendario(db, body.calendarioInternoId)
    _validar_calendario(db, body.calendarioLegalId)
    deps_ids = [d.dependeDeModeloId for d in body.dependencias]
    for d in deps_ids:
        if db.get(GestaoAtivModelo, d) is None:
            raise RegraGestao(f"Atividade predecessora #{d} não encontrada.")
    _validar_sem_ciclo(db, mid, deps_ids)
    for login in (body.responsavelPadrao, body.revisorPadrao):
        if login:
            responsavel_ativo(db, login)

    m = _obter_modelo(db, mid) if mid else GestaoAtivModelo()
    if not mid:
        m.codigo = _slug_unico(db, GestaoAtivModelo, GestaoAtivModelo.codigo, body.nome)
    m.nome, m.descricao, m.departamento = body.nome, body.descricao, body.departamento
    m.tipo, m.periodicidade = body.tipo, body.periodicidade
    m.regra_interna_json, m.regra_legal_json = _regra_dump(body.regraInterna), _regra_dump(body.regraLegal)
    m.deslocamento_mes_legal, m.deslocamento_mes_interno = body.deslocamentoMesLegal, body.deslocamentoMesInterno
    m.calendario_interno_id, m.calendario_legal_id = body.calendarioInternoId, body.calendarioLegalId
    m.responsavel_padrao, m.revisor_padrao = body.responsavelPadrao, body.revisorPadrao
    m.revisao_obrigatoria, m.evidencia_obrigatoria = body.revisaoObrigatoria, body.evidenciaObrigatoria
    m.por_estabelecimento = body.porEstabelecimento
    m.checklist_prefeituras = body.checklistPrefeituras
    m.referencia_normativa, m.vinculo_modulo_legado = body.referenciaNormativa, body.vinculoModuloLegado
    m.vigencia_inicio, m.vigencia_fim, m.ativo, m.alterado_por = body.vigenciaInicio, body.vigenciaFim, body.ativo, usuario
    if not mid:
        db.add(m)
    db.flush()

    db.query(GestaoAtivChecklistItem).filter(GestaoAtivChecklistItem.modelo_id == m.id).delete()
    for item in body.checklist:
        db.add(GestaoAtivChecklistItem(modelo_id=m.id, ordem=item.ordem, texto=item.texto, obrigatorio=item.obrigatorio))
    db.query(GestaoAtivDependencia).filter(GestaoAtivDependencia.modelo_id == m.id).delete()
    for dep in body.dependencias:
        db.add(GestaoAtivDependencia(modelo_id=m.id, depende_de_modelo_id=dep.dependeDeModeloId, obrigatoria=dep.obrigatoria))
    db.commit()
    return _modelo_out(db, m)


def excluir_modelo(db: Session, mid: int) -> None:
    m = _obter_modelo(db, mid)
    em_uso = db.execute(select(GestaoPerfilAtividade).where(GestaoPerfilAtividade.modelo_id == mid)).scalars().first()
    if em_uso:
        raise RegraGestao("Esta atividade está vinculada a um ou mais perfis: remova o vínculo antes.")
    db.delete(m)
    db.commit()


# ---------------------------------------------------------------- perfis ----
def _perfil_out(p: GestaoPerfil) -> Perfil:
    return Perfil(id=p.id, codigo=p.codigo, nome=p.nome, descricao=p.descricao, ativo=p.ativo,
                  regimeTributario=p.regime_tributario, alteradoEm=_iso(p.alterado_em), alteradoPor=p.alterado_por)


def listar_perfis(db: Session) -> list[Perfil]:
    return [_perfil_out(p) for p in db.execute(select(GestaoPerfil).order_by(GestaoPerfil.nome)).scalars()]


def _obter_perfil(db: Session, pid: int) -> GestaoPerfil:
    p = db.get(GestaoPerfil, pid)
    if p is None:
        raise NaoEncontrado("Perfil não encontrado.")
    return p


def gravar_perfil(db: Session, pid: int | None, body: PerfilIn, usuario: str) -> Perfil:
    if body.regimeTributario is not None:
        outro = db.execute(select(GestaoPerfil).where(GestaoPerfil.regime_tributario == body.regimeTributario)).scalars().first()
        if outro and outro.id != pid:
            raise RegraGestao(f"O regime «{body.regimeTributario}» já é representado pelo perfil «{outro.nome}».")
    p = _obter_perfil(db, pid) if pid else GestaoPerfil()
    if not pid:
        p.codigo = _slug_unico(db, GestaoPerfil, GestaoPerfil.codigo, body.nome)
    p.nome, p.descricao, p.ativo, p.regime_tributario, p.alterado_por = body.nome, body.descricao, body.ativo, body.regimeTributario, usuario
    if not pid:
        db.add(p)
    db.commit()
    if body.regimeTributario is not None:
        _sincronizar_empresas_do_regime(db, p, usuario)
    return _perfil_out(p)


def _sincronizar_empresas_do_regime(db: Session, perfil: GestaoPerfil, usuario: str) -> None:
    """Perfil recém-marcado (ou já marcado) como dono de um regime: vincula agora as empresas que já têm esse
    regime cadastrado e ainda não foram vinculadas — mesma rota que `gestao_empresas_service` usa ao gravar uma
    empresa, só que disparada pelo outro lado da relação (perfil em vez de empresa)."""
    from app.models.gestao import GestaoEmpresa
    from app.services import gestao_empresas_service as emp_svc
    empresas = db.execute(select(GestaoEmpresa).where(GestaoEmpresa.regime_tributario == perfil.regime_tributario,
                                                      GestaoEmpresa.ativo.is_(True))).scalars().all()
    for e in empresas:
        emp_svc.sincronizar_perfil_do_regime(db, e, usuario)


def excluir_perfil(db: Session, pid: int) -> None:
    p = _obter_perfil(db, pid)
    em_uso = db.execute(select(GestaoEmpresaPerfil).where(GestaoEmpresaPerfil.perfil_id == pid)).scalars().first()
    if em_uso:
        raise RegraGestao("Este perfil está vinculado a uma ou mais empresas: remova o vínculo antes.")
    db.query(GestaoPerfilAtividade).filter(GestaoPerfilAtividade.perfil_id == pid).delete()
    db.delete(p)
    db.commit()


def _sobrescrita_out(r) -> SobrescritaAtividade:
    return SobrescritaAtividade(
        aplicavel=r.aplicavel, periodicidade=r.periodicidade, regraInterna=_regra_load(r.regra_interna_json),
        regraLegal=_regra_load(r.regra_legal_json), deslocamentoMesLegal=r.deslocamento_mes_legal,
        deslocamentoMesInterno=r.deslocamento_mes_interno, calendarioInternoId=r.calendario_interno_id,
        calendarioLegalId=r.calendario_legal_id, responsavelPadrao=r.responsavel_padrao, revisorPadrao=r.revisor_padrao,
        revisaoObrigatoria=r.revisao_obrigatoria, evidenciaObrigatoria=r.evidencia_obrigatoria,
    )


def _aplicar_sobrescrita(destino, body: SobrescritaAtividade) -> None:
    destino.aplicavel = body.aplicavel
    destino.periodicidade = body.periodicidade
    destino.regra_interna_json = _regra_dump(body.regraInterna)
    destino.regra_legal_json = _regra_dump(body.regraLegal)
    destino.deslocamento_mes_legal = body.deslocamentoMesLegal
    destino.deslocamento_mes_interno = body.deslocamentoMesInterno
    destino.calendario_interno_id = body.calendarioInternoId
    destino.calendario_legal_id = body.calendarioLegalId
    destino.responsavel_padrao = body.responsavelPadrao
    destino.revisor_padrao = body.revisorPadrao
    destino.revisao_obrigatoria = body.revisaoObrigatoria
    destino.evidencia_obrigatoria = body.evidenciaObrigatoria


def listar_perfil_atividades(db: Session, pid: int) -> list[PerfilAtividade]:
    _obter_perfil(db, pid)
    nomes = {m.id: m.nome for m in db.execute(select(GestaoAtivModelo)).scalars()}
    q = select(GestaoPerfilAtividade).where(GestaoPerfilAtividade.perfil_id == pid)
    return [PerfilAtividade(id=r.id, perfilId=r.perfil_id, modeloId=r.modelo_id, modeloNome=nomes.get(r.modelo_id, ""),
                            sobrescrita=_sobrescrita_out(r)) for r in db.execute(q).scalars()]


def gravar_perfil_atividade(db: Session, pid: int, body: PerfilAtividadeIn, usuario: str) -> list[PerfilAtividade]:
    _obter_perfil(db, pid)
    if db.get(GestaoAtivModelo, body.modeloId) is None:
        raise NaoEncontrado("Atividade do catálogo não encontrada.")
    r = db.execute(select(GestaoPerfilAtividade).where(GestaoPerfilAtividade.perfil_id == pid,
                                                        GestaoPerfilAtividade.modelo_id == body.modeloId)).scalars().first()
    if r is None:
        r = GestaoPerfilAtividade(perfil_id=pid, modelo_id=body.modeloId)
        db.add(r)
    _aplicar_sobrescrita(r, body)
    r.alterado_por = usuario
    db.commit()
    return listar_perfil_atividades(db, pid)


def excluir_perfil_atividade(db: Session, pid: int, rid: int) -> list[PerfilAtividade]:
    r = db.get(GestaoPerfilAtividade, rid)
    if r is None or r.perfil_id != pid:
        raise NaoEncontrado("Vínculo perfil-atividade não encontrado.")
    db.delete(r)
    db.commit()
    return listar_perfil_atividades(db, pid)


# ---------------------------------------------------------------- empresa: perfis e exceções ----
def _nome_empresa(db: Session, chave: str, atual: str = "") -> str:
    from app.services import gestao_empresas_service as emp_svc
    return next((e.nome for e in emp_svc.listar(db) if e.chave == chave), atual or f"Empresa {chave}")


def _empresa_perfil_out(r: GestaoEmpresaPerfil, nomes: dict[int, str]) -> EmpresaPerfil:
    return EmpresaPerfil(id=r.id, empresa=r.empresa, empresaNome=r.empresa_nome, perfilId=r.perfil_id,
                         perfilNome=nomes.get(r.perfil_id, ""), vigenciaInicio=r.vigencia_inicio,
                         vigenciaFim=r.vigencia_fim, status=r.status)


def listar_empresa_perfis(db: Session, empresa: str) -> list[EmpresaPerfil]:
    nomes = {p.id: p.nome for p in db.execute(select(GestaoPerfil)).scalars()}
    q = select(GestaoEmpresaPerfil).where(GestaoEmpresaPerfil.empresa == empresa)
    return [_empresa_perfil_out(r, nomes) for r in db.execute(q).scalars()]


def listar_pendencias(db: Session) -> list[EmpresaPerfil]:
    """Vínculos sugeridos pela sincronização automática de regime, aguardando confirmação do gestor — nunca
    entram na resolução de hierarquia nem na geração da prévia enquanto não forem decididos."""
    nomes = {p.id: p.nome for p in db.execute(select(GestaoPerfil)).scalars()}
    q = select(GestaoEmpresaPerfil).where(GestaoEmpresaPerfil.status == "pendente").order_by(GestaoEmpresaPerfil.empresa_nome)
    return [_empresa_perfil_out(r, nomes) for r in db.execute(q).scalars()]


def decidir_pendencia(db: Session, empresa: str, rid: int, status: str, usuario: str) -> list[EmpresaPerfil]:
    r = db.get(GestaoEmpresaPerfil, rid)
    if r is None or r.empresa != empresa:
        raise NaoEncontrado("Vínculo empresa-perfil não encontrado.")
    r.status, r.alterado_por = status, usuario
    db.commit()
    return listar_empresa_perfis(db, empresa)


def gravar_empresa_perfil(db: Session, empresa: str, body: EmpresaPerfilIn, usuario: str) -> list[EmpresaPerfil]:
    """Vínculo manual pelo gestor — nasce (ou volta a ficar) "vinculada": é uma decisão explícita, nunca uma
    sugestão pendente (essa só nasce da sincronização automática de regime)."""
    if db.get(GestaoPerfil, body.perfilId) is None:
        raise NaoEncontrado("Perfil não encontrado.")
    r = db.execute(select(GestaoEmpresaPerfil).where(GestaoEmpresaPerfil.empresa == empresa,
                                                      GestaoEmpresaPerfil.perfil_id == body.perfilId,
                                                      GestaoEmpresaPerfil.vigencia_inicio == body.vigenciaInicio)).scalars().first()
    if r is None:
        r = GestaoEmpresaPerfil(empresa=empresa, perfil_id=body.perfilId, vigencia_inicio=body.vigenciaInicio)
        db.add(r)
    r.empresa_nome = _nome_empresa(db, empresa, r.empresa_nome)
    r.vigencia_fim, r.status, r.alterado_por = body.vigenciaFim, "vinculada", usuario
    db.commit()
    return listar_empresa_perfis(db, empresa)


def excluir_empresa_perfil(db: Session, empresa: str, rid: int) -> list[EmpresaPerfil]:
    r = db.get(GestaoEmpresaPerfil, rid)
    if r is None or r.empresa != empresa:
        raise NaoEncontrado("Vínculo empresa-perfil não encontrado.")
    db.delete(r)
    db.commit()
    return listar_empresa_perfis(db, empresa)


def listar_empresa_excecoes(db: Session, empresa: str) -> list[EmpresaExcecao]:
    nomes = {m.id: m.nome for m in db.execute(select(GestaoAtivModelo)).scalars()}
    q = select(GestaoEmpresaAtivExcecao).where(GestaoEmpresaAtivExcecao.empresa == empresa)
    return [EmpresaExcecao(id=r.id, empresa=r.empresa, empresaNome=r.empresa_nome, modeloId=r.modelo_id,
                           modeloNome=nomes.get(r.modelo_id, ""), sobrescrita=_sobrescrita_out(r),
                           vigenciaInicio=r.vigencia_inicio, vigenciaFim=r.vigencia_fim, motivo=r.motivo)
            for r in db.execute(q).scalars()]


def gravar_empresa_excecao(db: Session, empresa: str, body: EmpresaExcecaoIn, usuario: str) -> list[EmpresaExcecao]:
    if db.get(GestaoAtivModelo, body.modeloId) is None:
        raise NaoEncontrado("Atividade do catálogo não encontrada.")
    r = db.execute(select(GestaoEmpresaAtivExcecao).where(
        GestaoEmpresaAtivExcecao.empresa == empresa, GestaoEmpresaAtivExcecao.modelo_id == body.modeloId,
        GestaoEmpresaAtivExcecao.vigencia_inicio == body.vigenciaInicio)).scalars().first()
    if r is None:
        r = GestaoEmpresaAtivExcecao(empresa=empresa, modelo_id=body.modeloId, vigencia_inicio=body.vigenciaInicio)
        db.add(r)
    _aplicar_sobrescrita(r, body)
    r.empresa_nome, r.vigencia_fim, r.motivo, r.alterado_por = _nome_empresa(db, empresa, r.empresa_nome), body.vigenciaFim, body.motivo, usuario
    db.commit()
    return listar_empresa_excecoes(db, empresa)


def excluir_empresa_excecao(db: Session, empresa: str, rid: int) -> list[EmpresaExcecao]:
    r = db.get(GestaoEmpresaAtivExcecao, rid)
    if r is None or r.empresa != empresa:
        raise NaoEncontrado("Exceção não encontrada.")
    db.delete(r)
    db.commit()
    return listar_empresa_excecoes(db, empresa)


def _parcelas_pagas(mes_inicio: str, total_parcelas: int) -> int:
    hoje = date.today()
    ano_ini, mes_ini = int(mes_inicio[:4]), int(mes_inicio[5:7])
    decorridos = (hoje.year * 12 + hoje.month) - (ano_ini * 12 + mes_ini) + 1
    return max(0, min(total_parcelas, decorridos))


def _parcelamento_out(db: Session, r: GestaoEmpresaParcelamento, nomes: dict[int, str]) -> EmpresaParcelamento:
    pagas = _parcelas_pagas(r.mes_inicio, r.total_parcelas)
    return EmpresaParcelamento(
        id=r.id, empresa=r.empresa, empresaNome=r.empresa_nome, modeloId=r.modelo_id,
        modeloNome=nomes.get(r.modelo_id, ""), numeroParcelamento=r.numero_parcelamento,
        totalParcelas=r.total_parcelas, mesInicio=r.mes_inicio, parcelasPagas=pagas,
        parcelasFaltam=r.total_parcelas - pagas, observacoes=r.observacoes)


def listar_empresa_parcelamentos(db: Session, empresa: str) -> list[EmpresaParcelamento]:
    nomes = {m.id: m.nome for m in db.execute(select(GestaoAtivModelo)).scalars()}
    q = select(GestaoEmpresaParcelamento).where(GestaoEmpresaParcelamento.empresa == empresa)
    return [_parcelamento_out(db, r, nomes) for r in db.execute(q).scalars()]


def gravar_empresa_parcelamento(db: Session, empresa: str, body: EmpresaParcelamentoIn, usuario: str) -> list[EmpresaParcelamento]:
    if db.get(GestaoAtivModelo, body.modeloId) is None:
        raise NaoEncontrado("Atividade do catálogo não encontrada.")
    r = db.execute(select(GestaoEmpresaParcelamento).where(
        GestaoEmpresaParcelamento.empresa == empresa, GestaoEmpresaParcelamento.modelo_id == body.modeloId,
    )).scalars().first()
    if r is None:
        r = GestaoEmpresaParcelamento(empresa=empresa, modelo_id=body.modeloId)
        db.add(r)
    r.empresa_nome = _nome_empresa(db, empresa, r.empresa_nome)
    r.numero_parcelamento, r.total_parcelas = body.numeroParcelamento, body.totalParcelas
    r.mes_inicio, r.observacoes, r.alterado_por = body.mesInicio, body.observacoes, usuario
    db.commit()
    return listar_empresa_parcelamentos(db, empresa)


def excluir_empresa_parcelamento(db: Session, empresa: str, rid: int) -> list[EmpresaParcelamento]:
    r = db.get(GestaoEmpresaParcelamento, rid)
    if r is None or r.empresa != empresa:
        raise NaoEncontrado("Parcelamento não encontrado.")
    db.delete(r)
    db.commit()
    return listar_empresa_parcelamentos(db, empresa)


# ---------------------------------------------------------------- catálogo global de prefeituras ----
def _prefeitura_out(r: GestaoPrefeitura) -> Prefeitura:
    return Prefeitura(id=r.id, nome=r.nome, uf=r.uf, ativa=r.ativa)


def listar_prefeituras(db: Session) -> list[Prefeitura]:
    q = select(GestaoPrefeitura).order_by(GestaoPrefeitura.nome)
    return [_prefeitura_out(r) for r in db.execute(q).scalars()]


def gravar_prefeitura(db: Session, rid: int, body: PrefeituraIn, usuario: str) -> list[Prefeitura]:
    r = db.get(GestaoPrefeitura, rid) if rid else None
    if rid and r is None:
        raise NaoEncontrado("Prefeitura não encontrada.")
    if r is None:
        r = GestaoPrefeitura()
        db.add(r)
    r.nome, r.uf, r.ativa, r.alterado_por = body.nome, body.uf, body.ativa, usuario
    db.commit()
    return listar_prefeituras(db)


def excluir_prefeitura(db: Session, rid: int) -> list[Prefeitura]:
    r = db.get(GestaoPrefeitura, rid)
    if r is None:
        raise NaoEncontrado("Prefeitura não encontrada.")
    db.delete(r)
    db.commit()
    return listar_prefeituras(db)


# ---------------------------------------------------------------- hierarquia modelo → perfil → empresa ----
def _vigente(data_ref: str, inicio: str, fim: str) -> bool:
    return (not inicio or inicio <= data_ref) and (not fim or data_ref <= fim)


def _perfis_vigentes_da_empresa(db: Session, empresa: str, modelo_id: int, data_ref: str) -> list[GestaoPerfilAtividade]:
    vinculos = db.execute(select(GestaoEmpresaPerfil).where(GestaoEmpresaPerfil.empresa == empresa,
                                                            GestaoEmpresaPerfil.status == "vinculada")).scalars().all()
    perfil_ids = [v.perfil_id for v in vinculos if _vigente(data_ref, v.vigencia_inicio, v.vigencia_fim)]
    if not perfil_ids:
        return []
    q = select(GestaoPerfilAtividade).where(GestaoPerfilAtividade.perfil_id.in_(perfil_ids),
                                             GestaoPerfilAtividade.modelo_id == modelo_id)
    return list(db.execute(q).scalars())


def _igual(a: Any, b: Any) -> bool:
    da = a.model_dump() if hasattr(a, "model_dump") else a
    db_ = b.model_dump() if hasattr(b, "model_dump") else b
    return da == db_


def resolver_campo(campo: str, valor_modelo: Any, candidatos_perfil: list[tuple[int, Any]], valor_empresa: Any,
                    nomes_perfil: dict[int, str]) -> tuple[Any, str, ConflitoRegra | None]:
    """`candidatos_perfil` já vem filtrado só com os perfis que têm valor não-None nesse campo."""
    if valor_empresa is not None:
        return valor_empresa, "empresa", None
    if not candidatos_perfil:
        return valor_modelo, "modelo", None
    base_id, base_valor = candidatos_perfil[0]
    for pid, v in candidatos_perfil[1:]:
        if not _igual(v, base_valor):
            return valor_modelo, "modelo", ConflitoRegra(
                campo=campo, perfilAId=base_id, perfilANome=nomes_perfil.get(base_id, ""),
                perfilBId=pid, perfilBNome=nomes_perfil.get(pid, ""))
    return base_valor, "perfil", None


_CAMPOS_MODELO_ATTR = {
    "aplicavel": None, "periodicidade": "periodicidade", "regraInterna": None, "regraLegal": None,
    "deslocamentoMesLegal": "deslocamento_mes_legal", "deslocamentoMesInterno": "deslocamento_mes_interno",
    "calendarioInternoId": "calendario_interno_id", "calendarioLegalId": "calendario_legal_id",
    "responsavelPadrao": "responsavel_padrao", "revisorPadrao": "revisor_padrao",
    "revisaoObrigatoria": "revisao_obrigatoria", "evidenciaObrigatoria": "evidencia_obrigatoria",
}
_CAMPOS_ORM_ATTR = {
    "aplicavel": "aplicavel", "periodicidade": "periodicidade", "regraInterna": "regra_interna_json",
    "regraLegal": "regra_legal_json", "deslocamentoMesLegal": "deslocamento_mes_legal",
    "deslocamentoMesInterno": "deslocamento_mes_interno", "calendarioInternoId": "calendario_interno_id",
    "calendarioLegalId": "calendario_legal_id", "responsavelPadrao": "responsavel_padrao", "revisorPadrao": "revisor_padrao",
    "revisaoObrigatoria": "revisao_obrigatoria", "evidenciaObrigatoria": "evidencia_obrigatoria",
}


def resolver_atividade_para_empresa(db: Session, modelo: GestaoAtivModelo, empresa: str,
                                     data_ref: str) -> tuple[dict[str, Any], list[ConflitoRegra]]:
    """Resolve todos os campos sobrepuníveis para (modelo, empresa, data_ref). Devolve {campo: (valor, origem)}
    e a lista de conflitos encontrados (campo continua valendo pelo modelo enquanto o conflito não é resolvido
    por uma exceção de empresa)."""
    perfis = _perfis_vigentes_da_empresa(db, empresa, modelo.id, data_ref)
    nomes_perfil = {p.id: p.nome for p in db.execute(select(GestaoPerfil)).scalars()}
    excecao = db.execute(select(GestaoEmpresaAtivExcecao).where(
        GestaoEmpresaAtivExcecao.empresa == empresa, GestaoEmpresaAtivExcecao.modelo_id == modelo.id)).scalars().all()
    excecao_vigente = next((e for e in excecao if _vigente(data_ref, e.vigencia_inicio, e.vigencia_fim)), None)

    resultado: dict[str, Any] = {}
    conflitos: list[ConflitoRegra] = []
    for campo in _CAMPOS_SOBRESCRITA:
        orm_attr = _CAMPOS_ORM_ATTR[campo]
        eh_regra = campo in ("regraInterna", "regraLegal")
        modelo_attr = _CAMPOS_MODELO_ATTR[campo]
        if eh_regra:
            valor_modelo = _regra_load(getattr(modelo, orm_attr))
        elif modelo_attr:
            valor_modelo = getattr(modelo, modelo_attr)
        else:  # "aplicavel" não existe no modelo — uma atividade do catálogo é sempre aplicável por padrão
            valor_modelo = True

        valor_empresa = getattr(excecao_vigente, orm_attr) if excecao_vigente is not None else None
        if eh_regra and excecao_vigente is not None:
            valor_empresa = _regra_load(valor_empresa)

        candidatos = []
        for p in perfis:
            bruto = getattr(p, orm_attr)
            v = _regra_load(bruto) if eh_regra else bruto
            if v is not None:
                candidatos.append((p.id, v))

        valor, origem, conflito = resolver_campo(campo, valor_modelo, candidatos, valor_empresa, nomes_perfil)
        resultado[campo] = (valor, origem)
        if conflito:
            conflitos.append(conflito)
    return resultado, conflitos


def atividades_aplicaveis_da_empresa(db: Session, empresa: str, data_ref: str) -> list[int]:
    """Ids de modelo candidatos para a empresa em `data_ref`: atividades dos perfis vigentes dela, mais
    atividades com exceção de empresa vigente que declara `aplicavel=True` mesmo sem perfil, menos as que uma
    exceção vigente declara `aplicavel=False` (exclusão pontual de uma atividade herdada do perfil)."""
    vinculos = db.execute(select(GestaoEmpresaPerfil).where(GestaoEmpresaPerfil.empresa == empresa,
                                                            GestaoEmpresaPerfil.status == "vinculada")).scalars().all()
    perfil_ids = [v.perfil_id for v in vinculos if _vigente(data_ref, v.vigencia_inicio, v.vigencia_fim)]
    ids = set()
    if perfil_ids:
        q = select(GestaoPerfilAtividade.modelo_id).where(GestaoPerfilAtividade.perfil_id.in_(perfil_ids))
        ids.update(db.execute(q).scalars())
    excecoes = db.execute(select(GestaoEmpresaAtivExcecao).where(GestaoEmpresaAtivExcecao.empresa == empresa)).scalars().all()
    for e in excecoes:
        if not _vigente(data_ref, e.vigencia_inicio, e.vigencia_fim):
            continue
        if e.aplicavel is True:
            ids.add(e.modelo_id)
        elif e.aplicavel is False:
            ids.discard(e.modelo_id)
    return sorted(ids)


def _nao_uteis_de(db: Session, cal_id: str | None):
    """Dias não úteis de um calendário, compondo a cadeia de `base_calendario_id` (calendário em camadas)."""
    def fn(mes: str) -> set[str]:
        if not cal_id:
            return set()
        ids, atual, vistos = [], cal_id, set()
        while atual and atual not in vistos:
            vistos.add(atual)
            ids.append(atual)
            cal = db.get(GestaoCalendario, atual)
            atual = cal.base_calendario_id if cal else None
        q = select(GestaoCalendarioDia.data).where(GestaoCalendarioDia.calendario_id.in_(ids),
                                                    GestaoCalendarioDia.data.like(f"{mes}-%"))
        return set(db.execute(q).scalars())
    return fn


@dataclass
class OcorrenciaCalculada:
    resultado: venc.ResultadoOcorrencia
    origem_interna: str
    origem_legal: str
    conflitos: list[ConflitoRegra]
    responsavel: str
    revisor: str
    resolvido: dict[str, Any]


def calcular_ocorrencia(db: Session, modelo: GestaoAtivModelo, empresa: str, competencia: str) -> OcorrenciaCalculada:
    """Resolve a hierarquia modelo→perfil→empresa para (modelo, empresa) e calcula o prazo efetivo da
    competência, pelo motor de vencimento. Reaproveitado por `pre_visualizar` (Fase 1) e pela geração da
    prévia mensal (Fase 2)."""
    resolvido, conflitos = resolver_atividade_para_empresa(db, modelo, empresa, competencia + "-01")

    regra_interna, origem_interna = resolvido["regraInterna"]
    regra_legal, origem_legal = resolvido["regraLegal"]
    cal_interno_id, _ = resolvido["calendarioInternoId"]
    cal_legal_id, _ = resolvido["calendarioLegalId"]
    deslocamento_legal, _ = resolvido["deslocamentoMesLegal"]
    deslocamento_interno, _ = resolvido["deslocamentoMesInterno"]
    responsavel, _ = resolvido["responsavelPadrao"]
    revisor, _ = resolvido["revisorPadrao"]
    if regra_interna is None:
        raise RegraGestao("Esta atividade não tem regra de prazo interno resolvida (obrigatória para atividade recorrente).")

    resultado = venc.resolver_ocorrencia(
        competencia=competencia, deslocamento_mes_legal=deslocamento_legal, deslocamento_mes_interno=deslocamento_interno,
        regra_legal=_regra_motor(regra_legal), regra_interna=_regra_motor(regra_interna),
        nao_uteis_legal_por_mes=_nao_uteis_de(db, cal_legal_id), nao_uteis_interno_por_mes=_nao_uteis_de(db, cal_interno_id),
    )
    return OcorrenciaCalculada(resultado=resultado, origem_interna=origem_interna, origem_legal=origem_legal,
                               conflitos=conflitos, responsavel=responsavel or "", revisor=revisor or "", resolvido=resolvido)


def pre_visualizar(db: Session, modelo_id: int, empresa: str, competencia: str) -> PreVisualizacaoOcorrencia:
    modelo = _obter_modelo(db, modelo_id)
    c = calcular_ocorrencia(db, modelo, empresa, competencia)
    r = c.resultado
    return PreVisualizacaoOcorrencia(
        competencia=competencia,
        prazoLegalNominal=r.prazo_legal_nominal.isoformat() if r.prazo_legal_nominal else None,
        prazoLegalEfetivo=r.prazo_legal_efetivo.isoformat() if r.prazo_legal_efetivo else None,
        prazoInternoNominal=r.prazo_interno_nominal.isoformat(),
        prazoInternoEfetivo=r.prazo_interno_efetivo.isoformat(),
        origemRegraInterna=c.origem_interna, origemRegraLegal=c.origem_legal, conflitos=c.conflitos,
    )
