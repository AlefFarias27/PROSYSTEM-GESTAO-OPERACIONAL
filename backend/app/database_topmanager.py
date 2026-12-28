"""Conexão de CONSULTA com o TopManager (SQL Server) — empresas do grupo fora do Focco (só leitura).

O repositório (`repositories/topmanager_repository.py`) só emite SELECT. Tudo aqui é lazy: nada conecta
no import, então o boot da API não depende do TopManager estar de pé — a rota que lê a fonte é que paga
(e mostra) a eventual falha.
Sem pool (NullPool): leituras raras (cache de 10 min) não devem deixar conexão ociosa aberta no ERP.
"""
import logging
import threading

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL
from sqlalchemy.pool import NullPool

from app.config import settings

log = logging.getLogger("app.topmanager")

_trava = threading.Lock()
_engine: Engine | None = None


class FonteTopManagerError(Exception):
    """Falha de configuração, conexão ou consulta no SQL Server do TopManager, com mensagem para o usuário."""


def detalhe_sqlserver(exc: Exception) -> str:
    """Primeira linha do erro do driver, sem o SQL nem credenciais."""
    return str(getattr(exc, "orig", None) or exc).strip().splitlines()[0]


def engine_topmanager() -> Engine:
    """Engine do SQL Server (criada uma vez). Levanta FonteTopManagerError se não der."""
    global _engine
    if not settings.topmanager_configurado:
        raise FonteTopManagerError(
            "Fonte TopManager não configurada: defina TOPMANAGER_HOST, TOPMANAGER_DATABASE, "
            "TOPMANAGER_USERNAME e TOPMANAGER_PASSWORD no ambiente do backend."
        )
    with _trava:
        if _engine is None:
            url = URL.create(
                "mssql+pymssql",
                username=settings.topmanager_username,
                password=settings.topmanager_password,
                host=settings.topmanager_host,
                port=settings.topmanager_port,
                database=settings.topmanager_database,
            )
            try:
                _engine = create_engine(url, poolclass=NullPool)
            except Exception as exc:  # driver ausente/incompatível...
                log.error("Falha ao preparar o driver SQL Server: %s", exc)
                raise FonteTopManagerError(f"Não foi possível preparar o driver do SQL Server: {exc}") from exc
        return _engine
