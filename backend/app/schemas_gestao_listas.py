"""Schemas do cadastro genérico de valores de lista (combobox com busca e criação inline)."""
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas_gestao import Obrigatorio

CategoriaLista = Literal["departamento", "orgao", "referencia_normativa"]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ValorLista(BaseModel):
    id: int
    categoria: CategoriaLista
    valor: str
    ativo: bool
    alteradoEm: str | None
    alteradoPor: str


class ValorListaIn(_Entrada):
    valor: Obrigatorio
    ativo: bool = True
