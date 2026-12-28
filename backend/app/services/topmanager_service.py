"""Empresas do TopManager (só leitura), com cache de 10 minutos.

São as empresas do grupo que operam pelo TopManager e não fecham balancete no Focco (hoje: Triple 3
Engenharia, AJDS, Aroeira 333, Isatrê, Triple 3 Imóveis, 333 Empreendimentos/Engenharia/Participações, DVH
Participações, AJ Gestão Imobiliária). `gestao_empresas_service.listar()` descarta qualquer uma cuja raiz de
CNPJ já apareça no Focco (ex.: Projeart matriz/filial/atacado), para nunca duplicar a mesma empresa.
Levanta FonteTopManagerError com o TopManager fora do ar ou sem configuração. Nada é gravado no TopManager.
`TOPMANAGER_MOCK=true` troca a leitura real por uma lista fictícia (dev/teste local) — nunca ligar em produção.
"""
import threading
import time
from collections.abc import Callable
from typing import TypeVar

from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.database_topmanager import FonteTopManagerError, detalhe_sqlserver, engine_topmanager
from app.repositories import topmanager_repository as tm
from app.schemas_gestao import EmpresaGestao

# Nomes fictícios para TOPMANAGER_MOCK=true (dev/teste local, sem conectar em nada).
_NOMES_MOCK = [
    "Fictícia Engenharia e Construções Ltda", "Exemplo Comércio de Materiais Ltda", "Mock Participações S.A.",
    "Teste Serviços Contábeis Ltda", "Horizonte Distribuidora Ltda", "Vértice Empreendimentos Imobiliários Ltda",
    "Alvorada Transportes e Logística Ltda", "Cardeal Indústria e Comércio Ltda", "Planalto Incorporadora Ltda",
    "Vanguarda Tecnologia Ltda", "Sul Mineração Ltda", "Atlântico Agropecuária Ltda",
    "Estrela Serviços Gerais Ltda", "Bússola Consultoria Empresarial Ltda", "Pioneira Alimentos Ltda",
    "Cristal Embalagens Ltda", "Meridiano Energia Ltda", "Girassol Hotelaria Ltda",
    "Trilha Eventos e Produções Ltda", "Zênite Holding Participações S.A.",
]

T = TypeVar("T")
CACHE_SEGUNDOS = 600

# Faixa reservada para as chaves destas empresas — nunca colide com um código do Focco (números pequenos)
# nem com a faixa das avulsas (`gestao_empresas_service._FAIXA_AVULSA = 9_000_000_000`).
FAIXA_TOPMANAGER = 8_000_000_000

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


def _mock() -> list[EmpresaGestao]:
    return [EmpresaGestao(chave=str(FAIXA_TOPMANAGER + i), nome=nome, cnpj=_cnpj(f"9000{i:04d}000100"), empresas=[], origem="topmanager")
            for i, nome in enumerate(_NOMES_MOCK, start=1)]


def empresas(atualizar: bool = False) -> list[EmpresaGestao]:
    if settings.topmanager_mock:
        return _guardado("empresas", atualizar, _mock)

    def ler() -> list[EmpresaGestao]:
        try:
            with engine_topmanager().connect() as conn:
                linhas = tm.empresas(conn)
        except SQLAlchemyError as exc:
            raise FonteTopManagerError(f"Falha ao ler as empresas no TopManager: {detalhe_sqlserver(exc)}") from exc
        return [EmpresaGestao(chave=str(FAIXA_TOPMANAGER + cd), nome=nome, cnpj=_cnpj(cnpj), empresas=[], origem="topmanager")
                for cd, nome, cnpj in linhas]
    return _guardado("empresas", atualizar, ler)
