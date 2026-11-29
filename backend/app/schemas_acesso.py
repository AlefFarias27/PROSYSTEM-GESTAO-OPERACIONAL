"""Schemas Pydantic da Central de Acesso (contrato em docs/acesso-api.md)."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.services.acesso_telas import IDS_TELAS

Nivel = Literal["ver", "editar"]
Situacao = Literal["ativo", "inativo", "pendente"]
Modo = Literal["perfil", "tela"]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]


def _so_telas_conhecidas(v: dict[str, str]) -> dict[str, str]:
    desconhecidas = sorted(set(v) - IDS_TELAS)
    if desconhecidas:
        raise ValueError(f"telas desconhecidas: {', '.join(desconhecidas)}")
    return v


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Tela(BaseModel):
    id: str
    nome: str
    grupo: str


class MeuAcesso(BaseModel):
    """O que o usuário da sessão pode fazer (o front monta menu e botões com isso)."""
    username: str
    nome: str
    admin: bool
    situacao: Situacao
    perfil: str | None
    permissoes: dict[str, Nivel]


class PerfilIn(_Entrada):
    nome: Texto = Field(min_length=1, max_length=80)
    descricao: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    permissoes: dict[str, Nivel] = Field(default_factory=dict)

    _telas = field_validator("permissoes")(_so_telas_conhecidas)


class Perfil(BaseModel):
    id: int
    nome: str
    descricao: str
    permissoes: dict[str, Nivel]
    sistema: bool
    usuarios: int
    alteradoEm: str | None
    alteradoPor: str


class UsuarioIn(_Entrada):
    nome: Texto = ""
    email: Texto = ""
    situacao: Literal["ativo", "inativo"] = "ativo"
    modo: Modo = "perfil"
    perfilId: int | None = None
    permissoes: dict[str, Nivel] = Field(default_factory=dict)

    _telas = field_validator("permissoes")(_so_telas_conhecidas)


class Usuario(BaseModel):
    username: str
    nome: str
    email: str
    situacao: Situacao
    modo: Modo
    perfilId: int | None
    perfil: str | None
    permissoes: dict[str, Nivel]
    ultimoAcesso: str | None
    alteradoEm: str | None
    alteradoPor: str
