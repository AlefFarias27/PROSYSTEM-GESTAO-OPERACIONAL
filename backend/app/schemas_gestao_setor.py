"""Gestão Operacional › Setores: hierarquia de pessoas (organograma) com vigência, e responsável pela empresa.
Contrato: ver `backend/app/routers/gestao_setor.py` e a seção nova de `gestao_catalogo.py`.
"""
from pydantic import BaseModel, ConfigDict

from app.schemas_gestao import Obrigatorio


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SetorMembro(BaseModel):
    id: int
    setorId: int
    usuario: str
    cargo: str
    superior: str
    vigenciaInicio: str
    vigenciaFim: str


class SetorMembroIn(_Entrada):
    setorId: int
    usuario: Obrigatorio
    cargo: str = ""
    superior: str = ""
    vigenciaInicio: str = ""
    vigenciaFim: str = ""


class Setor(BaseModel):
    id: int
    nome: str
    ativo: bool
    membros: list[SetorMembro] = []


class SetorIn(_Entrada):
    nome: Obrigatorio
    ativo: bool = True


class EmpresaResponsavel(BaseModel):
    id: int
    empresa: str
    responsavel: str
    vigenciaInicio: str
    vigenciaFim: str


class EmpresaResponsavelIn(_Entrada):
    responsavel: Obrigatorio
    vigenciaInicio: str = ""
    vigenciaFim: str = ""
