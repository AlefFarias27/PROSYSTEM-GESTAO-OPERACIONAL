"""Parametrização tributária por empresa e exercício (regime cadastrado para comparar com o que o MIT
declara) e o catálogo de código de receita esperado por tributo/regime (checagem secundária do motor de
validação). `tributacaoLucro`/`regimePisCofins` usam o mesmo domínio oficial do campo `DadosIniciais` do MIT
(ver `gestao_mit_codigos`, campo='tributacaoLucro'/'regimePisCofins', para os rótulos)."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas_gestao import Competencia, Obrigatorio, TextoLongo


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


TributacaoLucro = Literal["1", "2", "3", "4", "5", "6", "7"]
RegimePisCofins = Literal["1", "2", "3", "4"]
EnquadramentoLucroReal = Literal["obrigatorio", "opcao", ""]
MomentoApuracao = Literal["", "estimativa_mensal", "ajuste_anual"]
Tributo = Literal["IRPJ", "CSLL", "PIS", "COFINS"]
CompetenciaOpcional = Annotated[str, StringConstraints(pattern=r"^(\d{4}-(0[1-9]|1[0-2]))?$")]


class ParametrizacaoTributaria(BaseModel):
    id: int
    empresa: str
    empresaNome: str
    cnpj: str
    anoCalendario: int
    tributacaoLucro: TributacaoLucro
    enquadramentoLucroReal: EnquadramentoLucroReal
    regimePisCofins: RegimePisCofins
    vigenciaInicio: str
    vigenciaFim: str
    observacoes: str


class ParametrizacaoTributariaIn(_Entrada):
    anoCalendario: int = Field(ge=1900, le=2199)
    tributacaoLucro: TributacaoLucro
    enquadramentoLucroReal: EnquadramentoLucroReal = ""
    regimePisCofins: RegimePisCofins
    vigenciaInicio: Competencia
    vigenciaFim: CompetenciaOpcional = ""
    observacoes: TextoLongo = ""


class CodigoReceita(BaseModel):
    id: int
    tributo: Tributo
    tributacaoLucro: TributacaoLucro | Literal[""]
    enquadramentoLucroReal: EnquadramentoLucroReal
    momentoApuracao: MomentoApuracao
    regimePisCofins: RegimePisCofins | Literal[""]
    codigo: str
    vigenciaInicio: str
    vigenciaFim: str
    ativo: bool


class CodigoReceitaIn(_Entrada):
    tributo: Tributo
    tributacaoLucro: TributacaoLucro | Literal[""] = ""
    enquadramentoLucroReal: EnquadramentoLucroReal = ""
    momentoApuracao: MomentoApuracao = ""
    regimePisCofins: RegimePisCofins | Literal[""] = ""
    codigo: Obrigatorio
    vigenciaInicio: CompetenciaOpcional = ""
    vigenciaFim: CompetenciaOpcional = ""
    ativo: bool = True


class EmpresaCodigoReceitaExcecao(BaseModel):
    id: int
    empresa: str
    empresaNome: str
    tributo: Tributo
    codigo: str
    vigenciaInicio: str
    vigenciaFim: str
    motivo: str


class EmpresaCodigoReceitaExcecaoIn(_Entrada):
    tributo: Tributo
    codigo: Obrigatorio
    vigenciaInicio: CompetenciaOpcional = ""
    vigenciaFim: CompetenciaOpcional = ""
    motivo: Obrigatorio
