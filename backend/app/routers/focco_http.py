"""Tratamento HTTP comum das rotas que leem o Oracle do Focco (DRE, Tributário, Demonstrações).

  exigir_focco()            503 quando o backend não tem o Oracle configurado
  chamar_focco(fn, *args)   exige o Oracle, executa a leitura e troca FonteFoccoError por 502
                            (a mensagem do serviço já vem pronta para o usuário)
Erros próprios de cada módulo (empresa desconhecida, recorte grande…) ficam no router dele.
"""
from collections.abc import Callable
from typing import TypeVar

from fastapi import HTTPException

from app.config import settings
from app.database_focco import FonteFoccoError

T = TypeVar("T")

SEM_FOCCO = ("Fonte Oracle não configurada neste ambiente: defina FOCCO_HOST, "
             "FOCCO_SERVICE_NAME, FOCCO_USERNAME e FOCCO_PASSWORD no backend.")


def exigir_focco() -> None:
    if not settings.focco_configurado:
        raise HTTPException(status_code=503, detail=SEM_FOCCO)


def chamar_focco(fn: Callable[..., T], *args, **kwargs) -> T:
    exigir_focco()
    try:
        return fn(*args, **kwargs)
    except FonteFoccoError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
