"""Parametrização tributária por empresa e exercício, usada pelo motor de validação do MIT (e reutilizável
por uma futura auditoria de DCTF — por isso vive separado de `gestao_validacao.py`, sem nada específico do
MIT no nome). `tributacao_lucro` e `regime_pis_cofins` usam o mesmo domínio oficial de
`DadosIniciais.TributacaoLucro`/`DadosIniciais.RegimePisCofins` do MIT (1-7 e 1-4, ver
`gestao_mit_codigos` campo='tributacaoLucro'/'regimePisCofins') — comparados direto, sem tradução, contra o
que o documento declara. `GestaoCodigoReceita` é só para a checagem secundária (código de receita esperado
por tributo); não ter o regime catalogado aqui nunca falha sozinho, vira `nao_verificado`.
"""
from sqlalchemy import Boolean, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.gestao import _Auditoria


class GestaoEmpresaParametrizacaoTributaria(_Auditoria, Base):
    """Regime tributário de uma empresa num ano-calendário, com histórico por vigência — mudança de regime
    nunca edita o exercício já fechado, só fecha a vigência atual (`vigencia_fim`) e cria uma linha nova."""
    __tablename__ = "gestao_empresa_parametrizacao_tributaria"
    __table_args__ = (UniqueConstraint("empresa", "vigencia_inicio", name="uq_gestao_empresa_parametrizacao_tributaria"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    cnpj: Mapped[str] = mapped_column(String(20), default="", server_default="")
    ano_calendario: Mapped[int] = mapped_column(Integer)
    tributacao_lucro: Mapped[str] = mapped_column(String(2))
    enquadramento_lucro_real: Mapped[str] = mapped_column(String(20), default="", server_default="")
    regime_pis_cofins: Mapped[str] = mapped_column(String(2))
    vigencia_inicio: Mapped[str] = mapped_column(String(7))
    vigencia_fim: Mapped[str] = mapped_column(String(7), default="", server_default="")
    observacoes: Mapped[str] = mapped_column(Text, default="", server_default="")


class GestaoCodigoReceita(_Auditoria, Base):
    """Catálogo global (não por empresa) do código de receita esperado por tributo/regime — só usado pela
    checagem secundária (código de débito do MIT batendo com o esperado). Regime sem linha aqui (ex.
    Arbitrado/Imune/Isenta/Simples, ou PIS/COFINS misto/não se aplica) é proposital: a checagem vira
    `nao_verificado`, nunca falha sozinha."""
    __tablename__ = "gestao_codigos_receita"
    __table_args__ = (
        UniqueConstraint(
            "tributo", "tributacao_lucro", "enquadramento_lucro_real", "momento_apuracao", "regime_pis_cofins",
            "vigencia_inicio", name="uq_gestao_codigos_receita",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tributo: Mapped[str] = mapped_column(String(10))  # IRPJ | CSLL | PIS | COFINS
    tributacao_lucro: Mapped[str] = mapped_column(String(2), default="", server_default="")
    enquadramento_lucro_real: Mapped[str] = mapped_column(String(20), default="", server_default="")
    # Só quando tributacao_lucro="1" (Real Anual) — "estimativa_mensal" (jan-nov) | "ajuste_anual" (dezembro,
    # decidido pelo mês da competência na resolução, nunca cadastrado pelo usuário).
    momento_apuracao: Mapped[str] = mapped_column(String(20), default="", server_default="")
    regime_pis_cofins: Mapped[str] = mapped_column(String(2), default="", server_default="")
    codigo: Mapped[str] = mapped_column(String(20))
    vigencia_inicio: Mapped[str] = mapped_column(String(7), default="", server_default="")
    vigencia_fim: Mapped[str] = mapped_column(String(7), default="", server_default="")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoEmpresaCodigoReceitaExcecao(_Auditoria, Base):
    """Override pontual do código de receita esperado para uma empresa+tributo — prioridade máxima sobre
    `GestaoCodigoReceita`, sempre com justificativa (mesmo espírito de `GestaoEmpresaAtivExcecao`)."""
    __tablename__ = "gestao_empresa_codigo_receita_excecoes"
    __table_args__ = (
        UniqueConstraint("empresa", "tributo", "vigencia_inicio", name="uq_gestao_empresa_codigo_receita_excecoes"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    tributo: Mapped[str] = mapped_column(String(10))
    codigo: Mapped[str] = mapped_column(String(20))
    vigencia_inicio: Mapped[str] = mapped_column(String(7), default="", server_default="")
    vigencia_fim: Mapped[str] = mapped_column(String(7), default="", server_default="")
    motivo: Mapped[str] = mapped_column(Text)
