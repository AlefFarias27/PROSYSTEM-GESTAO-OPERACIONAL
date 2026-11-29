"""Empresas e plano de contas do Focco (só leitura), com cache de 10 minutos.

- Empresas: matriz + filiais agrupadas pela raiz do CNPJ (uma «empresa» = o grupo; `chave` = código da matriz),
  como nas Demonstrações do ProSystem · Contabilidade.
- Plano: todas as contas (níveis 1 a 5) e, em cada analítica, as empresas em que está cadastrada (com a
  descrição e o reduzido de lá), já agrupadas como acima.
Levanta FonteFoccoError com o Focco fora do ar ou sem configuração. Nada é gravado no Focco.
"""
import threading
import time
from collections.abc import Callable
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
