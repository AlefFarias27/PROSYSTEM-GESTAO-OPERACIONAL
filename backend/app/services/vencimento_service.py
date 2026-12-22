"""Motor de vencimento — primitivas de data puras (sem Session, sem SQLAlchemy), reaproveitadas em todo o
sistema e testáveis como função isolada.

`dia_util`/`avancar`/`programado` foram RELOCADAS para cá, sem mudar assinatura nem comportamento: eram,
respectivamente, de `gestao_balancete_service.py` (fechamento do balancete: Nº dia útil do mês seguinte à
competência) e `gestao_service.py` (atividades fiscais recorrentes: avanço por âncora de dia). Os dois services
agora só reexportam (`from app.services.vencimento_service import ...`) — os testes de caracterização
`test_dia_util_do_mes_seguinte`/`test_avancar_respeita_o_dia_e_a_periodicidade` continuam passando sem mudar
nenhum assert, prova de que a relocação não alterou comportamento.

O resto do módulo é o motor novo do catálogo de atividades (Fase 1 do Planejamento): mais rico que os dois
motores acima (dia fixo com política para dia inexistente, Nº dia útil a partir do início OU do fim do mês,
dia da semana + Nª ocorrência, offset em dias corridos/úteis antes/depois de uma referência, prazo interno
derivado do legal), com tratamento de dia não útil independente por regra. Ordem de cálculo fixa, ver
`resolver_ocorrencia`.
"""
import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal, Union

# ---------------------------------------------------------------- relocado do balancete ----
def dia_util(mes: str, n: int, nao_uteis: set[str]) -> str:
    """Nº dia útil do mês (segunda a sexta fora dos dias não úteis); pedido além do último, fica no último."""
    d, ultimo, conta = date(int(mes[:4]), int(mes[5:7]), 1), "", 0
    while d.month == int(mes[5:7]):
        iso = d.isoformat()
        if d.weekday() < 5 and iso not in nao_uteis:
            conta, ultimo = conta + 1, iso
            if conta == n:
                return iso
        d += timedelta(days=1)
    return ultimo


# ---------------------------------------------------------------- relocado das atividades fiscais ----
MESES = {"Mensal": 1, "Bimestral": 2, "Trimestral": 3, "Semestral": 6, "Anual": 12}


def avancar(data: str, periodicidade: str, ancora: int) -> str:
    """Próximo vencimento depois de `data` pela periodicidade; nos meses, o dia volta à âncora quando cabe."""
    d = date.fromisoformat(data)
    if periodicidade == "Semanal":
        return (d + timedelta(days=7)).isoformat()
    total = d.year * 12 + (d.month - 1) + MESES[periodicidade]
    ano, mes = divmod(total, 12)
    mes += 1
    return date(ano, mes, min(ancora, calendar.monthrange(ano, mes)[1])).isoformat()


def programado(primeiro: str, periodicidade: str, concluidas: int) -> str:
    """Vencimento em aberto depois de `concluidas` ocorrências desde o primeiro vencimento."""
    v, ancora = primeiro, date.fromisoformat(primeiro).day
    for _ in range(concluidas):
        v = avancar(v, periodicidade, ancora)
    return v


# ---------------------------------------------------------------- motor novo: dias não úteis ----
AjusteDiaNaoUtil = Literal["antecipar", "postergar", "manter"]


def eh_util(d: date, nao_uteis: set[str]) -> bool:
    return d.weekday() < 5 and d.isoformat() not in nao_uteis


def ajustar(d: date, nao_uteis: set[str], politica: AjusteDiaNaoUtil) -> date:
    """Aplica a política de dia não útil a uma data NOMINAL já calculada (dia fixo, dia da semana, offset em dias
    corridos). Regras que já calculam direto em dia útil (Nº dia útil do mês, offset em dias úteis) não passam
    por aqui — o resultado delas já é útil por construção."""
    if politica == "manter" or eh_util(d, nao_uteis):
        return d
    passo = timedelta(days=-1) if politica == "antecipar" else timedelta(days=1)
    while not eh_util(d, nao_uteis):
        d += passo
    return d


def _ultimo_dia_mes(ano: int, mes: int) -> int:
    return calendar.monthrange(ano, mes)[1]


def mes_deslocado(mes: str, deslocamento: int) -> str:
    """`mes` («AAAA-MM») deslocado em `deslocamento` meses (0 = mesmo mês, 1 = mês seguinte, ...)."""
    ano, m = int(mes[:4]), int(mes[5:7])
    total = ano * 12 + (m - 1) + deslocamento
    a, mm = divmod(total, 12)
    return f"{a:04d}-{mm + 1:02d}"


# ---------------------------------------------------------------- motor novo: tipos de regra ----
@dataclass(frozen=True)
class DiaFixoMes:
    """Dia fixo (1-31) do mês de referência. `dia_inexistente`: o que fazer quando o mês não tem esse dia
    (ex. 31 em fevereiro) — «ultimo_dia_mes» usa o último dia do mês, «bloquear» levanta erro para revisão."""
    dia: int
    dia_inexistente: Literal["ultimo_dia_mes", "bloquear"] = "ultimo_dia_mes"
    ajuste: AjusteDiaNaoUtil = "manter"
    tipo: Literal["dia_fixo_mes"] = "dia_fixo_mes"


@dataclass(frozen=True)
class DiaUtilMes:
    """Nº dia útil do mês de referência, contado a partir do início (1º dia útil, 2º...) ou do fim (último,
    penúltimo...). Já é calculado direto em dia útil — sem ajuste adicional."""
    n: int
    a_partir_do: Literal["inicio", "fim"] = "inicio"
    tipo: Literal["dia_util_mes"] = "dia_util_mes"


@dataclass(frozen=True)
class DiaSemanaOcorrencia:
    """Dia da semana (0=segunda…6=domingo) na Nª ocorrência do mês; `ocorrencia=-1` = a última."""
    dia_semana: int
    ocorrencia: int = 1
    ajuste: AjusteDiaNaoUtil = "manter"
    tipo: Literal["dia_semana_ocorrencia"] = "dia_semana_ocorrencia"


@dataclass(frozen=True)
class OffsetDias:
    """N dias (corridos ou úteis) antes/depois do início ou fim da competência de origem. Em dias úteis o
    resultado já é útil por construção; em dias corridos, `ajuste` resolve se cair num dia não útil."""
    quantidade: int
    unidade: Literal["corridos", "uteis"] = "corridos"
    direcao: Literal["antes", "depois"] = "depois"
    referencia: Literal["inicio_competencia", "fim_competencia"] = "fim_competencia"
    ajuste: AjusteDiaNaoUtil = "manter"
    tipo: Literal["offset_dias"] = "offset_dias"


@dataclass(frozen=True)
class DerivadoDoLegal:
    """Prazo interno = prazo legal (quantidade=0) ou N dias (corridos/úteis) antes dele. Só válido para o
    prazo interno — não há sentido num prazo legal "derivado de si mesmo"."""
    quantidade: int = 0
    unidade: Literal["corridos", "uteis"] = "uteis"
    ajuste: AjusteDiaNaoUtil = "manter"
    tipo: Literal["derivado_do_legal"] = "derivado_do_legal"


@dataclass(frozen=True)
class SemPrazo:
    """Explicitamente "não há esta regra nesta camada" — distinto de `None` (que significa "não informado,
    herda da camada de cima"). Só faz sentido para o prazo legal (o interno é obrigatório em recorrentes)."""
    tipo: Literal["nenhum"] = "nenhum"


RegraVencimento = Union[DiaFixoMes, DiaUtilMes, DiaSemanaOcorrencia, OffsetDias, DerivadoDoLegal, SemPrazo]


class RegraInvalida(ValueError):
    """Configuração que exige revisão manual (ex.: dia fixo inexistente com política «bloquear», N-ésimo dia
    útil/dia da semana além do que o mês comporta)."""


def _dia_util_a_partir_do_fim(mes: str, n: int, nao_uteis: set[str]) -> date:
    ano, mm = int(mes[:4]), int(mes[5:7])
    d, conta = date(ano, mm, _ultimo_dia_mes(ano, mm)), 0
    while d.month == mm:
        if eh_util(d, nao_uteis):
            conta += 1
            if conta == n:
                return d
        d -= timedelta(days=1)
    raise RegraInvalida(f"o mês {mes} não tem {n} dias úteis.")


def _dia_semana_ocorrencia(mes: str, dia_semana: int, ocorrencia: int) -> date:
    ano, mm = int(mes[:4]), int(mes[5:7])
    candidatos = []
    d = date(ano, mm, 1)
    while d.month == mm:
        if d.weekday() == dia_semana:
            candidatos.append(d)
        d += timedelta(days=1)
    try:
        return candidatos[ocorrencia - 1] if ocorrencia > 0 else candidatos[ocorrencia]
    except IndexError:
        raise RegraInvalida(f"o mês {mes} não tem essa ocorrência do dia da semana {dia_semana}.") from None


def _somar_uteis(d: date, quantidade: int, nao_uteis: set[str]) -> date:
    """Soma (ou subtrai, se negativo) dias ÚTEIS a partir do dia seguinte (positivo) ou anterior (negativo)."""
    passo = timedelta(days=1 if quantidade >= 0 else -1)
    restantes = abs(quantidade)
    while restantes:
        d += passo
        if eh_util(d, nao_uteis):
            restantes -= 1
    return d


def resolver_regra(
    regra: RegraVencimento,
    *,
    mes_referencia: str,
    inicio_competencia: date,
    fim_competencia: date,
    nao_uteis: set[str],
    prazo_legal: date | None = None,
) -> date:
    """Resolve UMA regra (já no mês de referência, após deslocamento) para uma data nominal/efetiva.
    `prazo_legal` só é necessário para `DerivadoDoLegal`."""
    if isinstance(regra, DiaFixoMes):
        ano, mm = int(mes_referencia[:4]), int(mes_referencia[5:7])
        ultimo = _ultimo_dia_mes(ano, mm)
        if regra.dia > ultimo:
            if regra.dia_inexistente == "bloquear":
                raise RegraInvalida(f"o dia {regra.dia} não existe em {mes_referencia} — configuração exige revisão.")
            nominal = date(ano, mm, ultimo)
        else:
            nominal = date(ano, mm, regra.dia)
        return ajustar(nominal, nao_uteis, regra.ajuste)

    if isinstance(regra, DiaUtilMes):
        if regra.a_partir_do == "inicio":
            return date.fromisoformat(dia_util(mes_referencia, regra.n, nao_uteis))
        return _dia_util_a_partir_do_fim(mes_referencia, regra.n, nao_uteis)

    if isinstance(regra, DiaSemanaOcorrencia):
        nominal = _dia_semana_ocorrencia(mes_referencia, regra.dia_semana, regra.ocorrencia)
        return ajustar(nominal, nao_uteis, regra.ajuste)

    if isinstance(regra, OffsetDias):
        base = inicio_competencia if regra.referencia == "inicio_competencia" else fim_competencia
        sinal = 1 if regra.direcao == "depois" else -1
        if regra.unidade == "uteis":
            return _somar_uteis(base, sinal * regra.quantidade, nao_uteis)
        return ajustar(base + timedelta(days=sinal * regra.quantidade), nao_uteis, regra.ajuste)

    if isinstance(regra, DerivadoDoLegal):
        if prazo_legal is None:
            raise RegraInvalida("prazo interno derivado do legal, mas não há prazo legal calculado.")
        if regra.quantidade == 0:
            return prazo_legal
        if regra.unidade == "uteis":
            return _somar_uteis(prazo_legal, -regra.quantidade, nao_uteis)
        return ajustar(prazo_legal - timedelta(days=regra.quantidade), nao_uteis, regra.ajuste)

    raise RegraInvalida(f"tipo de regra sem prazo calculável: {getattr(regra, 'tipo', regra)}")


@dataclass(frozen=True)
class ResultadoOcorrencia:
    prazo_legal_nominal: date | None
    prazo_legal_efetivo: date | None
    prazo_interno_nominal: date
    prazo_interno_efetivo: date


def resolver_ocorrencia(
    *,
    competencia: str,
    deslocamento_mes_legal: int,
    deslocamento_mes_interno: int,
    regra_legal: RegraVencimento | None,
    regra_interna: RegraVencimento,
    nao_uteis_legal_por_mes,
    nao_uteis_interno_por_mes,
) -> ResultadoOcorrencia:
    """Ordem fixa (seção 8.5 da especificação): mês do prazo legal → regra legal → mês do prazo interno →
    regra interna (podendo depender do legal já calculado). `nao_uteis_*_por_mes` é uma função
    `mes -> set[str]` (o chamador resolve o calendário certo para cada mês, inclusive composto em camadas).
    """
    mes_legal = mes_deslocado(competencia, deslocamento_mes_legal)
    inicio_comp = date(int(competencia[:4]), int(competencia[5:7]), 1)
    fim_comp = date(int(mes_legal[:4]), int(mes_legal[5:7]), 1) - timedelta(days=1) if deslocamento_mes_legal else \
        date(int(competencia[:4]), int(competencia[5:7]), _ultimo_dia_mes(int(competencia[:4]), int(competencia[5:7])))

    prazo_legal_nominal = prazo_legal_efetivo = None
    if regra_legal is not None and not isinstance(regra_legal, SemPrazo):
        prazo_legal_efetivo = resolver_regra(
            regra_legal, mes_referencia=mes_legal, inicio_competencia=inicio_comp, fim_competencia=fim_comp,
            nao_uteis=nao_uteis_legal_por_mes(mes_legal),
        )
        prazo_legal_nominal = prazo_legal_efetivo

    mes_interno = mes_deslocado(competencia, deslocamento_mes_interno)
    prazo_interno_efetivo = resolver_regra(
        regra_interna, mes_referencia=mes_interno, inicio_competencia=inicio_comp, fim_competencia=fim_comp,
        nao_uteis=nao_uteis_interno_por_mes(mes_interno), prazo_legal=prazo_legal_efetivo,
    )
    return ResultadoOcorrencia(
        prazo_legal_nominal=prazo_legal_nominal, prazo_legal_efetivo=prazo_legal_efetivo,
        prazo_interno_nominal=prazo_interno_efetivo, prazo_interno_efetivo=prazo_interno_efetivo,
    )
