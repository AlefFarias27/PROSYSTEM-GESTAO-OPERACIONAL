"""Empresas e plano de contas do Focco (só leitura), com cache de 10 minutos.

- Empresas: matriz + filiais agrupadas pela raiz do CNPJ (uma «empresa» = o grupo; `chave` = código da matriz),
  como nas Demonstrações do ProSystem · Contabilidade.
- Plano: todas as contas (níveis 1 a 5) e, em cada analítica, as empresas em que está cadastrada (com a
  descrição e o reduzido de lá), já agrupadas como acima.
Levanta FonteFoccoError com o Focco fora do ar ou sem configuração. Nada é gravado no Focco.
"""
import calendar
import threading
import time
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import TypeVar

from sqlalchemy.exc import SQLAlchemyError

from app.database_focco import FonteFoccoError, detalhe_oracle, engine_focco
from app.repositories import focco_repository as focco
from app.schemas_gestao import ContaFoccoPlano, EmpresaConta, EmpresaFocco

T = TypeVar("T")
CACHE_SEGUNDOS = 600
NIVEL_POR_TAMANHO = {1: 1, 2: 2, 4: 3, 6: 4, 10: 5}

_trava = threading.Lock()
_cache: dict[str, tuple[float, object]] = {}


def _guardado(chave: str, atualizar: bool, ler: Callable[[], T]) -> T:
    agora = time.monotonic()
    with _trava:
        g = _cache.get(chave)
        if g and not atualizar and agora - g[0] < CACHE_SEGUNDOS:
            return g[1]  # type: ignore[return-value]
    valor = ler()
    with _trava:
        _cache[chave] = (agora, valor)
    return valor


def limpar_cache() -> None:
    with _trava:
        _cache.clear()


def _cnpj(digitos: str) -> str:
    d = "".join(c for c in digitos if c.isdigit())
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:14]}" if len(d) == 14 else d


def agrupar_empresas(linhas: list[tuple[int, str, str]]) -> list[EmpresaFocco]:
    """Agrupa por raiz do CNPJ; nome/CNPJ da matriz (0001) ou, sem ela, do menor código."""
    grupos: dict[str, list[tuple[int, str, str]]] = {}
    for eid, razao, cnpj in linhas:
        digitos = "".join(c for c in cnpj if c.isdigit())
        raiz = digitos[:8] if len(digitos) == 14 else f"E{eid}"
        grupos.setdefault(raiz, []).append((eid, razao, digitos))
    saida = []
    for itens in grupos.values():
        itens.sort()
        matriz = next((i for i in itens if i[2][8:12] == "0001"), itens[0])
        saida.append(EmpresaFocco(chave=str(matriz[0]), nome=matriz[1], cnpj=_cnpj(matriz[2]), empresas=[i[0] for i in itens]))
    return sorted(saida, key=lambda e: int(e.chave))


def _txt(v) -> str:
    return str(v or "").strip()


def montar_plano(plano: list[tuple], vinculos: list[tuple], empresas: list[tuple[int, str, str]]) -> list[ContaFoccoPlano]:
    grupo_de = {eid: g for g in agrupar_empresas(empresas) for eid in g.empresas}
    por_conta: dict[str, dict[int, EmpresaConta]] = {}
    for cta, empr, desc, red in vinculos:
        e = int(empr)
        g = grupo_de.get(e)
        chave = int(g.chave) if g else e
        da_conta = por_conta.setdefault(_txt(cta), {})
        item = da_conta.get(chave)
        if item is None:
            da_conta[chave] = EmpresaConta(empresa=chave, descricao=_txt(desc), reduzido=_txt(red))
        elif e == chave:  # descrição e reduzido da matriz
            item.descricao, item.reduzido = _txt(desc), _txt(red)
    return [ContaFoccoPlano(conta=_txt(cta), descricao=_txt(desc), reduzido=_txt(red), nivel=NIVEL_POR_TAMANHO.get(len(_txt(cta)), 5),
                            ativa=bool(at), empresas=sorted(por_conta.get(_txt(cta), {}).values(), key=lambda x: x.empresa))
            for cta, desc, red, at in plano]


def empresas(atualizar: bool = False) -> list[EmpresaFocco]:
    def ler() -> list[EmpresaFocco]:
        try:
            with engine_focco().connect() as conn:
                return agrupar_empresas(focco.empresas(conn))
        except SQLAlchemyError as exc:
            raise FonteFoccoError(f"Falha ao ler as empresas no Focco: {detalhe_oracle(exc)}") from exc
    return _guardado("empresas", atualizar, ler)


def plano(atualizar: bool = False) -> list[ContaFoccoPlano]:
    def ler() -> list[ContaFoccoPlano]:
        try:
            with engine_focco().connect() as conn:
                return montar_plano(focco.plano(conn), focco.empresas_das_contas(conn), focco.empresas(conn))
        except SQLAlchemyError as exc:
            raise FonteFoccoError(f"Falha ao ler o plano de contas no Focco: {detalhe_oracle(exc)}") from exc
    return _guardado("plano", atualizar, ler)


def apuracao_icms_mensal(focco_empresa_id: int, competencia: str) -> dict[str, float]:
    """Livro de Apuração do ICMS (linhas 01/05/13/14 — débito, crédito, a recolher e saldo credor a
    transportar) de UM estabelecimento do Focco (`TEMPRESAS.ID`) numa competência `AAAA-MM`. Sem cache
    (chamado pontualmente, uma vez por validação) — fórmula validada célula a célula contra o RFIS0304 real
    (ver QUERY/FISCAL/CONFERENCIA_ICMS no db_consulta)."""
    ano, mes = int(competencia[:4]), int(competencia[5:7])
    dt_ini = date(ano, mes, 1)
    dt_fim = date(ano, mes, calendar.monthrange(ano, mes)[1])
    try:
        with engine_focco().connect() as conn:
            r = focco.apuracao_icms(conn, focco_empresa_id, dt_ini, dt_fim)
    except SQLAlchemyError as exc:
        raise FonteFoccoError(f"Falha ao ler a apuração de ICMS no Focco: {detalhe_oracle(exc)}") from exc
    l1, l5, l9 = r["L1"], r["L5"], r["L9"]
    l2, l3, l6, l7, l12 = r["L2"], r["L3"], r["L6"], r["L7"], r["L12"]
    l4, l8 = l1 + l2 + l3, l5 + l6 + l7
    l10 = l8 + l9
    l11 = max(l4 - l10, Decimal("0"))
    l13 = max(l11 - l12, Decimal("0"))
    l14 = max(l10 - l4, Decimal("0"))
    return {"debito": float(l1), "credito": float(l5), "recolher": float(l13), "saldo_credor": float(l14)}


def apuracao_ipi_mensal(focco_empresa_id: int, competencia: str) -> dict[str, float]:
    """Livro de Apuração do IPI (débito, crédito, saldo credor apurado e saldo devedor a recolher) de UM
    estabelecimento do Focco (`TEMPRESAS.ID`) numa competência `AAAA-MM`. Sem cache — fórmula validada
    contra 2 recibos reais (Matriz 11/2026 e Filial Atacadista 10/2026). As linhas "débito"/"crédito" do
    recibo são só o valor operacional do mês (sem ajustes do fiscal nem saldo anterior) — os ajustes e o
    saldo anterior só entram no "saldo credor apurado"/"a recolher" finais, nunca nas linhas de débito/
    crédito em si."""
    ano, mes = int(competencia[:4]), int(competencia[5:7])
    dt_ini = date(ano, mes, 1)
    dt_fim = date(ano, mes, calendar.monthrange(ano, mes)[1])
    try:
        with engine_focco().connect() as conn:
            r = focco.apuracao_ipi(conn, focco_empresa_id, dt_ini, dt_fim)
    except SQLAlchemyError as exc:
        raise FonteFoccoError(f"Falha ao ler a apuração de IPI no Focco: {detalhe_oracle(exc)}") from exc
    debito_total = r["debito"] + r["ajuste_debito"]
    credito_total = r["credito"] + r["ajuste_credito"] + r["saldo_anterior"]
    saldo_credor = max(credito_total - debito_total, Decimal("0"))
    saldo_devedor = max(debito_total - credito_total, Decimal("0"))
    return {"debito": float(r["debito"]), "credito": float(r["credito"]),
            "saldo_credor": float(saldo_credor), "recolher": float(saldo_devedor)}


def faturamento_anual(empr_ids: tuple[int, ...], ano: int, atualizar: bool = False) -> float:
    """Receita bruta de vendas de um grupo de empresas (`EMPR_ID`, todas as da mesma raiz de CNPJ) num
    ano-calendário — mesma métrica do relatório oficial Focco "Faturamento" (produto/revenda/sucata/
    serviço/industrialização/frete). Cache de 10 min, mesma política das demais leituras."""
    chave = f"faturamento:{','.join(str(i) for i in sorted(empr_ids))}:{ano}"

    def ler() -> float:
        try:
            with engine_focco().connect() as conn:
                return focco.faturamento_anual(conn, list(empr_ids), ano)
        except SQLAlchemyError as exc:
            raise FonteFoccoError(f"Falha ao ler o faturamento no Focco: {detalhe_oracle(exc)}") from exc

    return _guardado(chave, atualizar, ler)


def faturamento_mensal(empr_ids: tuple[int, ...], ano: int, mes: int, atualizar: bool = False) -> float:
    """Mesma métrica de `faturamento_anual`, só que num único mês (`AAAA-MM`) — usado para conferir a Receita
    Bruta Auferida declarada no PGDAS-D (Simples Nacional). Cache de 10 min."""
    chave = f"faturamento_mes:{','.join(str(i) for i in sorted(empr_ids))}:{ano}-{mes:02d}"

    def ler() -> float:
        try:
            with engine_focco().connect() as conn:
                return focco.faturamento_mensal(conn, list(empr_ids), ano, mes)
        except SQLAlchemyError as exc:
            raise FonteFoccoError(f"Falha ao ler o faturamento no Focco: {detalhe_oracle(exc)}") from exc

    return _guardado(chave, atualizar, ler)


def apuracao_pis_cofins_mensal(empr_ids: tuple[int, ...], ano: int, mes: int, atualizar: bool = False) -> dict[str, float]:
    """Valor a recolher de PIS e de COFINS (chaves `"PIS"`/`"COFINS"`) de um grupo de empresas no mês —
    réplica do relatório oficial Focco "Apuração PIS/COFINS". Cache de 10 min."""
    chave = f"piscofins:{','.join(str(i) for i in sorted(empr_ids))}:{ano}-{mes:02d}"

    def ler() -> dict[str, float]:
        try:
            with engine_focco().connect() as conn:
                return focco.apuracao_pis_cofins_mensal(conn, list(empr_ids), ano, mes)
        except SQLAlchemyError as exc:
            raise FonteFoccoError(f"Falha ao ler a apuração de PIS/COFINS no Focco: {detalhe_oracle(exc)}") from exc

    return _guardado(chave, atualizar, ler)
