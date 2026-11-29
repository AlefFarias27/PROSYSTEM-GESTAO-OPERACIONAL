"""Conexão de CONSULTA com o Oracle do Focco — empresas e plano de contas (só leitura).

Mesmo arranjo do ProSystem · Contabilidade: a conta é a de consulta (read-only no servidor) e
o repositório (`repositories/focco_repository.py`) só emite SELECT, via SQLAlchemy Core.

O servidor Oracle usa verificador de senha antigo (0x939), que o `oracledb` NÃO aceita
em modo thin (erro DPY-3015). Por isso o driver sobe em modo THICK, com o Instant
Client instalado na imagem (ver Dockerfile e `ORACLE_CLIENT_LIB_DIR`).

Tudo aqui é lazy: nada conecta no import, então o boot da API não depende do Oracle
estar de pé — a rota que lê o Focco é que paga (e mostra) a eventual falha.
Sem pool (NullPool): leituras raras (cache de 10 min) não devem deixar conexão ociosa aberta no ERP.
"""
import logging
import threading

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL
from sqlalchemy.pool import NullPool

from app.config import settings

log = logging.getLogger("app.focco")

_trava = threading.Lock()
_engine: Engine | None = None


class FonteFoccoError(Exception):
    """Falha de configuração, conexão ou consulta no Oracle, com mensagem para o usuário."""


def detalhe_oracle(exc: Exception) -> str:
    """Primeira linha do erro do driver (ORA-/DPY-...), sem o SQL nem credenciais."""
    return str(getattr(exc, "orig", None) or exc).strip().splitlines()[0]


def mensagem_oracle(exc: Exception, view: str) -> str:
    """Texto para o usuário a partir de um erro do Oracle na leitura de uma view."""
    detalhe = detalhe_oracle(exc)
    if "ORA-00942" in detalhe:
        return (f"A view {view} não existe ou a conta de consulta não tem SELECT nela. "
                "Peça ao DBA para criá-la (backend/sql/oracle/) e dar o GRANT.")
    if "ORA-00904" in detalhe:
        return f"A view {view} não tem as colunas esperadas ({detalhe})."
    return f"Falha ao ler {view} no Oracle do Focco: {detalhe}"


def engine_focco() -> Engine:
    """Engine do Oracle (criada uma vez). Levanta FonteFoccoError se não der."""
    global _engine
    if not settings.focco_configurado:
        raise FonteFoccoError(
            "Fonte Oracle não configurada: defina FOCCO_HOST, FOCCO_SERVICE_NAME, "
            "FOCCO_USERNAME e FOCCO_PASSWORD no ambiente do backend."
        )
    with _trava:
        if _engine is None:
            url = URL.create(
                "oracle+oracledb",
                username=settings.focco_username,
                password=settings.focco_password,
                host=settings.focco_host,
                port=settings.focco_port,
                query={"service_name": settings.focco_service_name},
            )
            opcoes: dict = {"poolclass": NullPool}
            if settings.oracle_client_lib_dir:
                opcoes["thick_mode"] = {"lib_dir": settings.oracle_client_lib_dir}
            try:
                _engine = create_engine(url, **opcoes)
            except Exception as exc:  # Instant Client ausente/incompatível, driver faltando...
                log.error("Falha ao preparar o driver Oracle: %s", exc)
                raise FonteFoccoError(f"Não foi possível preparar o driver do Oracle: {exc}") from exc
        return _engine
