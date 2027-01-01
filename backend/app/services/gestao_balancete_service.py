"""Gestão Operacional › fechamento do balancete: a árvore do plano de contas do Focco de cada empresa, com a
situação de cada conta analítica (nível 5) no mês — OK, Em andamento, Não se aplica ou Pendente de terceiros
(exige pelo menos um comentário — ver `gestao_comentarios_service.py` — com o motivo da pendência;
`pendencia_resolvida_em` grava quando a conta sai dessa situação para outra); sem marca = pendente. Comentários
valem para qualquer situação, não só «pendente_terceiros». As contas de cima (níveis 1 a 4) só resumem as de
baixo (o navegador calcula).

Prazo = o Nº dia útil do mês seguinte à competência. Há o prazo geral e exceções por conta de qualquer nível
(valem para ela e as de baixo); vale a conta mais específica — o código mais longo que é prefixo da analítica.
Dia útil = segunda a sexta fora dos dias não úteis do calendário (Utilitários › Gestão Operacional › Calendário:
o escolhido no prazo geral; sem escolha, o que cobre o mês).

Responsável = por conta (ou geral) e por empresa (ou todas); na mesma conta, o da empresa vale antes do de todas.

Prazo e responsável valem **a partir de uma competência** (o responsável pode mudar de um mês para o outro);
regra vazia («herdar») a partir de um mês devolve a conta à regra de cima.

Quem vê: o gestor (ver `gestao_service.eh_gestor`) vê todas as contas ou só as suas; os demais, as contas de
que são responsáveis no mês e as de quem está abaixo deles na hierarquia de Setores (`gestao_service.
visiveis_para`). Marca a situação o responsável pela conta no mês, um superior dele na hierarquia, ou o gestor.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database_focco import FonteFoccoError
from app.models.gestao import (
    GestaoBalCompetenciaOculta, GestaoBalPrazo, GestaoBalResponsavel, GestaoBalSituacao, GestaoCalendario,
    GestaoCalendarioDia,
)
from app.schemas import SessionUser
from app.schemas_gestao import (
    Balancete, CalendarioOpcao, ContaBalancete, MarcaBalanceteIn, PrazoBalancete, PrazoBalanceteIn, RegrasBalancete,
    RegrasExclusaoResultado, ResponsavelBalancete, ResponsavelBalanceteIn, ResumoBalancete, ResumoEmpresa, ResumoResponsavel,
)
from app.services.vencimento_service import dia_util  # relocado — ver docstring de vencimento_service
from app.services import focco_service
from app.services import gestao_comentarios_service as comentarios
from app.services import gestao_service as gs
from app.services.gestao_service import NaoEncontrado, RegraGestao


class SemPermissao(PermissionError):
    pass


@dataclass(frozen=True)
class No:
    conta: str
    descricao: str
    nivel: int
    reduzido: str


# ---------------------------------------------------------------- plano ----
def plano_empresa(empresa: str) -> list[No]:
    """As analíticas (nível 5) ativas cadastradas na empresa no Focco e as sintéticas de cima delas, na ordem do
    código (o pai vem antes dos filhos). Levanta FonteFoccoError com o Focco fora do ar."""
    plano = focco_service.plano()
    sinteticas = {c.conta: c for c in plano if c.nivel < 5}
    tamanhos = sorted({len(k) for k in sinteticas})
    nos: dict[str, No] = {}
    for c in plano:
        if c.nivel != 5 or not c.ativa:
            continue
        e = next((x for x in c.empresas if str(x.empresa) == empresa), None)
        if e is None:
            continue
        nos[c.conta] = No(c.conta, e.descricao or c.descricao, 5, e.reduzido or c.reduzido)
        for n in tamanhos:
            s = sinteticas.get(c.conta[:n]) if n < len(c.conta) else None
            if s is not None and s.conta not in nos:
                nos[s.conta] = No(s.conta, s.descricao, s.nivel, s.reduzido)
    return [nos[k] for k in sorted(nos)]


def _nome_conta(conta: str, atual: str = "") -> str:
    """Descrição da conta no plano (qualquer nível). Focco fora do ar: mantém a gravada; conta que não existe: 422."""
    try:
        achada = next((c for c in focco_service.plano() if c.conta == conta), None)
    except FonteFoccoError:
        return atual
    if achada is None:
        raise RegraGestao(f"A conta {conta} não existe no plano de contas do Focco.")
    return achada.descricao


# ---------------------------------------------------------------- datas ----
def mes_seguinte(competencia: str) -> str:
    a, m = int(competencia[:4]), int(competencia[5:7])
    return f"{a + m // 12:04d}-{m % 12 + 1:02d}"


def _calendario(db: Session, escolhido: str, mes: str) -> tuple[str, set[str]]:
    """Nome e dias não úteis (do mês) do calendário escolhido; sem escolha, o primeiro cuja vigência cobre o mês."""
    cal = db.get(GestaoCalendario, escolhido) if escolhido else None
    if cal is None:
        for c in db.execute(select(GestaoCalendario).order_by(GestaoCalendario.id)).scalars():
            if (not c.inicio or c.inicio <= mes) and (not c.fim or mes <= c.fim):
                cal = c
                break
    if cal is None:
        return "", set()
    q = select(GestaoCalendarioDia.data).where(GestaoCalendarioDia.calendario_id == cal.id,
                                               GestaoCalendarioDia.data.like(f"{mes}-%"))
    return cal.nome, set(db.execute(q).scalars())


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


# ---------------------------------------------------------------- regras ----
def _vigente(regras: list, competencia: str):
    """A regra mais recente que já vale na competência (a lista vem em ordem de competência)."""
    atual = None
    for r in regras:
        if r.competencia > competencia:
            break
        atual = r
    return atual


def _origem(regra: str, conta: str) -> str:
    return "conta" if regra == conta else "grupo" if regra else "geral"


class _Mes:
    """Regras de prazo e responsável resolvidas para uma competência, com o calendário do mês seguinte."""

    def __init__(self, db: Session, competencia: str):
        self.competencia = competencia
        self._prazos: dict[str, list[GestaoBalPrazo]] = defaultdict(list)
        self._resps: dict[tuple[str, str], list[GestaoBalResponsavel]] = defaultdict(list)
        for p in db.execute(select(GestaoBalPrazo).order_by(GestaoBalPrazo.competencia)).scalars():
            self._prazos[p.conta].append(p)
        for r in db.execute(select(GestaoBalResponsavel).order_by(GestaoBalResponsavel.competencia)).scalars():
            self._resps[(r.empresa, r.conta)].append(r)
        self._tam_prazo = sorted({len(k) for k in self._prazos if k}, reverse=True)
        self._tam_resp = sorted({len(k[1]) for k in self._resps if k[1]}, reverse=True)
        geral = _vigente(self._prazos.get("", []), competencia)
        self.dia_geral = geral.dia_util if geral else None
        self.calendario, self._nao_uteis = _calendario(db, geral.calendario if geral else "", mes_seguinte(competencia))
        self._datas: dict[int, str] = {}

    def data(self, n: int | None) -> str:
        if not n:
            return ""
        if n not in self._datas:
            self._datas[n] = dia_util(mes_seguinte(self.competencia), n, self._nao_uteis)
        return self._datas[n]

    def prazo(self, conta: str) -> tuple[int | None, str]:
        for n in self._tam_prazo:
            if n <= len(conta):
                r = _vigente(self._prazos.get(conta[:n], []), self.competencia)
                if r is not None and r.dia_util:
                    return r.dia_util, _origem(conta[:n], conta)
        return (self.dia_geral, "geral") if self.dia_geral else (None, "")

    def responsavel(self, empresa: str, conta: str) -> tuple[str, str]:
        for prefixo in [conta[:n] for n in self._tam_resp if n <= len(conta)] + [""]:
            for emp in (empresa, ""):
                r = _vigente(self._resps.get((emp, prefixo), []), self.competencia)
                if r is not None and r.responsavel:
                    return r.responsavel, _origem(prefixo, conta)
        return "", ""


def _marcas(db: Session, empresa: str, competencia: str) -> dict[str, GestaoBalSituacao]:
    q = select(GestaoBalSituacao).where(GestaoBalSituacao.empresa == empresa, GestaoBalSituacao.competencia == competencia)
    return {m.conta: m for m in db.execute(q).scalars()}


def chave_comentario(empresa: str, competencia: str, conta: str) -> str:
    return f"{empresa}|{competencia}|{conta}"


def _folha(no: No, mes: _Mes, responsavel: tuple[str, str], marca: GestaoBalSituacao | None, total_comentarios: int = 0) -> ContaBalancete:
    n, origem = mes.prazo(no.conta)
    return ContaBalancete(
        conta=no.conta, descricao=no.descricao, nivel=5, reduzido=no.reduzido, diaUtil=n, prazo=mes.data(n),
        origemPrazo=origem, responsavel=responsavel[0], origemResponsavel=responsavel[1],
        situacao=marca.situacao if marca else "", totalComentarios=total_comentarios,
        marcadoPor=marca.alterado_por if marca else "", marcadoEm=_iso(marca.alterado_em) if marca else None,
        pendenciaResolvidaEm=_iso(marca.pendencia_resolvida_em) if marca else None,
    )


# ---------------------------------------------------------------- consulta e marcação ----
def competencia_oculta(db: Session, competencia: str) -> bool:
    return db.get(GestaoBalCompetenciaOculta, competencia) is not None


def balancete(db: Session, u: SessionUser, empresa: str, competencia: str, escopo: str, nos: list[No]) -> Balancete:
    visiveis, escopo_out = gs.escopo_visivel(db, u, escopo)
    if competencia_oculta(db, competencia):
        return Balancete(empresa=empresa, competencia=competencia, escopo=escopo_out,
                         diaUtilGeral=None, prazoGeral="", calendario="", contas=[], gerada=False)
    mes = _Mes(db, competencia)
    marcas = _marcas(db, empresa, competencia)
    chaves = [chave_comentario(empresa, competencia, no.conta) for no in nos if no.nivel == 5]
    contagens = comentarios.contagem(db, "balancete", chaves)
    folhas: dict[str, ContaBalancete] = {}
    for no in nos:
        if no.nivel != 5:
            continue
        resp = mes.responsavel(empresa, no.conta)
        if visiveis is None or resp[0] in visiveis:
            total = contagens.get(chave_comentario(empresa, competencia, no.conta), 0)
            folhas[no.conta] = _folha(no, mes, resp, marcas.get(no.conta), total)
    # Sintéticas: só as que têm alguma analítica visível embaixo.
    acima = {k[:n] for k in folhas for n in range(1, len(k))}
    contas = [folhas[no.conta] if no.nivel == 5 else ContaBalancete(conta=no.conta, descricao=no.descricao, nivel=no.nivel,
                                                                      reduzido=no.reduzido)
              for no in nos if no.conta in folhas or (no.nivel < 5 and no.conta in acima)]
    return Balancete(empresa=empresa, competencia=competencia, escopo=escopo_out,
                     diaUtilGeral=mes.dia_geral, prazoGeral=mes.data(mes.dia_geral), calendario=mes.calendario, contas=contas)


def marcar(db: Session, u: SessionUser, body: MarcaBalanceteIn, nos: list[No]) -> ContaBalancete:
    no = next((n for n in nos if n.conta == body.conta and n.nivel == 5), None)
    if no is None:
        raise RegraGestao(f"A conta {body.conta} não é analítica ativa no plano desta empresa no Focco.")
    mes = _Mes(db, body.competencia)
    resp = mes.responsavel(body.empresa, body.conta)
    if resp[0] not in gs.meus_e_subordinados(db, u) and not gs.eh_gestor(db, u):
        raise SemPermissao("Só o responsável pela conta no mês ou o gestor marca a situação.")
    eu = gs.login(u)
    chave = chave_comentario(body.empresa, body.competencia, body.conta)
    total = comentarios.contagem(db, "balancete", [chave]).get(chave, 0)
    if body.situacao == "pendente_terceiros" and total == 0:
        raise RegraGestao("Pendente de terceiros precisa de pelo menos um comentário com o motivo da pendência.")
    m = _marcas(db, body.empresa, body.competencia).get(body.conta)
    if not body.situacao:
        if m is not None:
            db.delete(m)
        m = None
    else:
        saia_de_terceiros = m is not None and m.situacao == "pendente_terceiros" and body.situacao != "pendente_terceiros"
        if m is None:
            m = GestaoBalSituacao(empresa=body.empresa, competencia=body.competencia, conta=body.conta)
            db.add(m)
        m.situacao, m.alterado_por, m.alterado_em = body.situacao, eu, datetime.now(timezone.utc)
        if body.situacao == "pendente_terceiros":
            m.pendencia_resolvida_em = None
        elif saia_de_terceiros:
            m.pendencia_resolvida_em = datetime.now(timezone.utc)
    db.commit()
    # Vínculo com o Planejamento de Atividades (Fase 3) — nunca falha a marcação em si, ver docstring do módulo.
    from app.services import gestao_sync_service
    gestao_sync_service.sincronizar(db, "balancete", body.conta, body.competencia, body.situacao)
    return _folha(no, mes, resp, m, total)


def resumo(db: Session, u: SessionUser, competencia: str, escopo: str) -> ResumoBalancete:
    """Por empresa e responsável: contas, concluídas (OK + não se aplica), em andamento, pendentes, em atraso e o
    próximo prazo em aberto — para a visão geral."""
    visiveis, escopo_out = gs.escopo_visivel(db, u, escopo)
    if competencia_oculta(db, competencia):
        return ResumoBalancete(competencia=competencia, escopo=escopo_out, prazoGeral="", empresas=[], gerada=False)
    mes = _Mes(db, competencia)
    hoje = date.today().isoformat()
    saida: list[ResumoEmpresa] = []
    aviso = ""
    try:
        empresas = gs.empresas_focco()
        planos = [(e, plano_empresa(e.chave)) for e in empresas]
    except FonteFoccoError as exc:
        planos, aviso = [], f"Plano de contas do Focco indisponível agora ({exc})."
    for e, nos in planos:
        marcas = _marcas(db, e.chave, competencia)
        por: dict[str, dict] = {}
        for no in nos:
            if no.nivel != 5:
                continue
            resp = mes.responsavel(e.chave, no.conta)[0]
            if visiveis is not None and resp not in visiveis:
                continue
            r = por.setdefault(resp, {"total": 0, "concluidas": 0, "andamento": 0, "pendentes": 0,
                                      "pendentesTerceiros": 0, "atrasadas": 0, "proximo": ""})
            sit = marcas[no.conta].situacao if no.conta in marcas else ""
            r["total"] += 1
            if sit in ("ok", "na"):
                r["concluidas"] += 1
                continue
            r["andamento" if sit == "andamento" else "pendentesTerceiros" if sit == "pendente_terceiros" else "pendentes"] += 1
            prazo = mes.data(mes.prazo(no.conta)[0])
            if prazo and prazo < hoje:
                r["atrasadas"] += 1
            if prazo and (not r["proximo"] or prazo < r["proximo"]):
                r["proximo"] = prazo
        if por:
            saida.append(ResumoEmpresa(empresa=e.chave, empresaNome=e.nome, porResponsavel=[
                ResumoResponsavel(responsavel=k, total=v["total"], concluidas=v["concluidas"], andamento=v["andamento"],
                                  pendentes=v["pendentes"], pendentesTerceiros=v["pendentesTerceiros"],
                                  atrasadas=v["atrasadas"], proximoPrazo=v["proximo"])
                for k, v in sorted(por.items())]))
    return ResumoBalancete(competencia=competencia, escopo=escopo_out, prazoGeral=mes.data(mes.dia_geral),
                           empresas=saida, aviso=aviso)


# ---------------------------------------------------------------- regras (gestor) ----
def _prazo_out(p: GestaoBalPrazo) -> PrazoBalancete:
    return PrazoBalancete(id=p.id, conta=p.conta, contaNome=p.conta_nome, competencia=p.competencia, diaUtil=p.dia_util,
                          calendario=p.calendario, alteradoEm=_iso(p.alterado_em), alteradoPor=p.alterado_por)


def _resp_out(r: GestaoBalResponsavel) -> ResponsavelBalancete:
    return ResponsavelBalancete(id=r.id, empresa=r.empresa, conta=r.conta, contaNome=r.conta_nome, competencia=r.competencia,
                                responsavel=r.responsavel, alteradoEm=_iso(r.alterado_em), alteradoPor=r.alterado_por)


def regras(db: Session) -> RegrasBalancete:
    prazos = db.execute(select(GestaoBalPrazo).order_by(GestaoBalPrazo.conta, GestaoBalPrazo.competencia)).scalars()
    resps = db.execute(select(GestaoBalResponsavel).order_by(GestaoBalResponsavel.conta, GestaoBalResponsavel.empresa,
                                                             GestaoBalResponsavel.competencia)).scalars()
    cals = db.execute(select(GestaoCalendario).order_by(GestaoCalendario.nome)).scalars()
    return RegrasBalancete(prazos=[_prazo_out(p) for p in prazos], responsaveis=[_resp_out(r) for r in resps],
                           calendarios=[CalendarioOpcao(id=c.id, nome=c.nome) for c in cals])


def gravar_prazo(db: Session, body: PrazoBalanceteIn, usuario: str) -> PrazoBalancete:
    calendario = body.calendario if not body.conta else ""
    if calendario and db.get(GestaoCalendario, calendario) is None:
        raise RegraGestao("Calendário não encontrado.")
    q = select(GestaoBalPrazo).where(GestaoBalPrazo.conta == body.conta, GestaoBalPrazo.competencia == body.competencia)
    p = db.execute(q).scalar_one_or_none()
    nome = _nome_conta(body.conta, p.conta_nome if p else "") if body.conta else ""
    if p is None:
        p = GestaoBalPrazo(conta=body.conta, competencia=body.competencia)
        db.add(p)
    p.conta_nome, p.dia_util, p.calendario, p.alterado_por = nome, body.diaUtil, calendario, usuario
    p.alterado_em = datetime.now(timezone.utc)
    db.commit()
    return _prazo_out(p)


def gravar_responsavel(db: Session, body: ResponsavelBalanceteIn, usuario: str) -> ResponsavelBalancete:
    login = gs.responsavel_ativo(db, body.responsavel) if body.responsavel else ""
    if body.empresa:
        try:
            if not any(e.chave == body.empresa for e in gs.empresas_focco()):
                raise RegraGestao(f"Empresa {body.empresa} não encontrada no Focco.")
        except FonteFoccoError:
            pass
    q = select(GestaoBalResponsavel).where(GestaoBalResponsavel.empresa == body.empresa,
                                           GestaoBalResponsavel.conta == body.conta,
                                           GestaoBalResponsavel.competencia == body.competencia)
    r = db.execute(q).scalar_one_or_none()
    nome = _nome_conta(body.conta, r.conta_nome if r else "") if body.conta else ""
    if r is None:
        r = GestaoBalResponsavel(empresa=body.empresa, conta=body.conta, competencia=body.competencia)
        db.add(r)
    r.conta_nome, r.responsavel, r.alterado_por, r.alterado_em = nome, login, usuario, datetime.now(timezone.utc)
    db.commit()
    return _resp_out(r)


def excluir_regra(db: Session, model, rid: int) -> None:
    r = db.get(model, rid)
    if r is None:
        raise NaoEncontrado("Regra não encontrada.")
    db.delete(r)
    db.commit()


def excluir_regras_da_competencia(db: Session, competencia: str) -> RegrasExclusaoResultado:
    """Apaga de uma vez todos os prazos e responsáveis (geral ou por conta) cadastrados exatamente nesta
    competência — não mexe em regras de outros meses nem nas situações já marcadas (`gestao_bal_situacoes`).
    Serve para desfazer um lote cadastrado errado sem precisar excluir regra por regra."""
    prazos = db.execute(select(GestaoBalPrazo).where(GestaoBalPrazo.competencia == competencia)).scalars().all()
    resps = db.execute(select(GestaoBalResponsavel).where(GestaoBalResponsavel.competencia == competencia)).scalars().all()
    for r in (*prazos, *resps):
        db.delete(r)
    db.commit()
    return RegrasExclusaoResultado(prazosRemovidos=len(prazos), responsaveisRemovidos=len(resps))


def ocultar_competencia(db: Session, competencia: str, usuario: str) -> None:
    """Marca a competência como "não gerada" (Cadastros › Fechamento do balancete): a árvore, o resumo e a
    Visão Geral passam a mostrá-la vazia, mesmo a árvore do Focco continuando a existir. Não apaga nada — nem
    regras, nem situações já marcadas — "gerar" de novo (`gerar_competencia`) traz tudo de volta sem perder
    nenhum trabalho registrado. Idempotente: já oculta não faz nada."""
    if db.get(GestaoBalCompetenciaOculta, competencia) is None:
        db.add(GestaoBalCompetenciaOculta(competencia=competencia, alterado_por=usuario))
        db.commit()


def gerar_competencia(db: Session, competencia: str) -> None:
    """Desfaz `ocultar_competencia`: a árvore do Focco, as regras e as situações já marcadas voltam a aparecer.
    Idempotente: já gerada (nunca ocultada, ou ocultada e já gerada de novo) não faz nada."""
    o = db.get(GestaoBalCompetenciaOculta, competencia)
    if o is not None:
        db.delete(o)
        db.commit()
