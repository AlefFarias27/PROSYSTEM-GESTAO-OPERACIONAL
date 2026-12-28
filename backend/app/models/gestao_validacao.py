"""Motor de comprovação fiscal (Fase 6): tipos de documento esperados por uma atividade-modelo (com os
campos a extrair de um XML ou PDF), regras de validação que cruzam esses campos entre si, com o cadastro da
empresa e com o fechamento do balancete, e o histórico de execuções (uma por rodada de "Rodar validação",
versionada — uma retificação gera execução nova, nunca substitui a anterior).

O MIT é a primeira configuração deste motor (seed em `alembic/versions/0015_mit_seed.py`); uma atividade
fiscal nova (ex. SPED) só precisa de um novo `GestaoTipoDocumento` (+ campos) e um novo conjunto de
`GestaoRegraValidacao` — não de código novo — salvo se precisar mesmo de uma operação genuinamente nova (ver
`services/gestao_regras_service.py`, que interpreta `GestaoRegraValidacao.operacao`).
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.gestao import _Auditoria


class GestaoTipoDocumento(_Auditoria, Base):
    """Um documento esperado por uma atividade-modelo (ex.: "XML MIT", "PDF Encerramento MIT")."""
    __tablename__ = "gestao_tipo_documento"
    __table_args__ = (UniqueConstraint("codigo", name="uq_gestao_tipo_documento_codigo"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"), index=True)
    codigo: Mapped[str] = mapped_column(String(40))
    nome: Mapped[str] = mapped_column(String(160))
    formato: Mapped[str] = mapped_column(String(10))  # xml | pdf
    obrigatorio: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoTipoDocumentoCampo(Base):
    """Uma regra de extração de campo dentro de um tipo de documento — xml: `xpath` (ponto a ponto;
    `repeticao_xpath` quando o campo é uma lista tipo `DebitosApurados/DebitoApurado`); pdf: `rotulo_ancora`
    (texto de referência a procurar no texto extraído) + `captura` (onde pegar o valor em relação ao rótulo)."""
    __tablename__ = "gestao_tipo_documento_campos"
    __table_args__ = (UniqueConstraint("tipo_documento_id", "campo", name="uq_gestao_tipo_documento_campos"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tipo_documento_id: Mapped[int] = mapped_column(ForeignKey("gestao_tipo_documento.id", ondelete="CASCADE"), index=True)
    campo: Mapped[str] = mapped_column(String(60))
    rotulo: Mapped[str] = mapped_column(String(160), default="", server_default="")
    tipo_dado: Mapped[str] = mapped_column(String(20))  # texto|data_mmaaaa|data_aaaammdd|decimal|lista_decimal
    xpath: Mapped[str] = mapped_column(String(300), default="", server_default="")
    repeticao_xpath: Mapped[str] = mapped_column(String(300), default="", server_default="")
    rotulo_ancora: Mapped[str] = mapped_column(String(160), default="", server_default="")
    captura: Mapped[str] = mapped_column(String(20), default="", server_default="")  # mesma_linha|linha_seguinte|proximo_valor_moeda
    pagina: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class GestaoRegraValidacao(_Auditoria, Base):
    """Uma verificação (ex. "A1", "C1") de uma atividade-modelo: o motor roda `operacao` com os
    `parametros_json` sobre os campos extraídos dos documentos da evidência + contexto (cadastro da empresa,
    fechamento do balancete, histórico de execuções)."""
    __tablename__ = "gestao_regras_validacao"
    __table_args__ = (UniqueConstraint("modelo_id", "codigo", name="uq_gestao_regras_validacao"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"), index=True)
    codigo: Mapped[str] = mapped_column(String(10))
    categoria: Mapped[str] = mapped_column(String(10), default="", server_default="")
    descricao: Mapped[str] = mapped_column(Text, default="", server_default="")
    severidade: Mapped[str] = mapped_column(String(10))  # erro|alerta
    operacao: Mapped[str] = mapped_column(String(40))
    parametros_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    ordem: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoValidacaoExecucao(Base):
    """Uma rodada de validação sobre os anexos atuais de uma evidência."""
    __tablename__ = "gestao_validacao_execucoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evidencia_id: Mapped[int] = mapped_column(ForeignKey("gestao_evidencias.id", ondelete="CASCADE"), index=True)
    versao: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    resultado_geral: Mapped[str] = mapped_column(String(20))  # aprovado|aprovado_ressalva|reprovado
    executado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    executado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Exceção do gestor (F3/geral — "REPROVADO bloqueia; só o gestor libera, com justificativa").
    liberado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    liberado_motivo: Mapped[str] = mapped_column(Text, default="", server_default="")
    liberado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GestaoValidacaoItem(Base):
    """Um item do relatório de uma execução."""
    __tablename__ = "gestao_validacao_itens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    execucao_id: Mapped[int] = mapped_column(ForeignKey("gestao_validacao_execucoes.id", ondelete="CASCADE"), index=True)
    codigo: Mapped[str] = mapped_column(String(10))
    categoria: Mapped[str] = mapped_column(String(10), default="", server_default="")
    severidade: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20))  # ok|alerta|erro|nao_verificado
    descricao: Mapped[str] = mapped_column(Text, default="", server_default="")
    valor_esperado: Mapped[str] = mapped_column(String(500), default="", server_default="")
    valor_encontrado: Mapped[str] = mapped_column(String(500), default="", server_default="")
    origem: Mapped[str] = mapped_column(String(300), default="", server_default="")
    orientacao: Mapped[str] = mapped_column(Text, default="", server_default="")
    ordem: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


# ---------------------------------------------------------------- cadastros de apoio do MIT ----
class GestaoMitCodigo(_Auditoria, Base):
    """Significado de um código do MIT (`formaTributacao`, `crvm`, `regimePisCofins`, `qualificacaoPj`,
    `codTrib`). Código não cadastrado aqui nunca é presumido — vira ALERTA "código não mapeado" no motor.
    `regime_relacionado` só é usado por `codTrib` (check D6 — qual regime aquele código de receita espera)."""
    __tablename__ = "gestao_mit_codigos"
    __table_args__ = (UniqueConstraint("campo", "codigo", name="uq_gestao_mit_codigos"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campo: Mapped[str] = mapped_column(String(30))
    codigo: Mapped[str] = mapped_column(String(20))
    significado: Mapped[str] = mapped_column(String(255))
    regime_relacionado: Mapped[str] = mapped_column(String(30), default="", server_default="")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoMitContaTributo(_Auditoria, Base):
    """Qual conta do plano de contas (Focco) é "a recolher" de um tributo, por empresa (`''` = geral) — usado
    no cruzamento com o fechamento do balancete (check E4). Sem linha para a empresa+tributo: NÃO VERIFICADO."""
    __tablename__ = "gestao_mit_conta_tributo"
    __table_args__ = (UniqueConstraint("empresa", "tributo", name="uq_gestao_mit_conta_tributo"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), default="", server_default="")
    tributo: Mapped[str] = mapped_column(String(30))
    conta: Mapped[str] = mapped_column(String(20))


class GestaoMitPrazo(_Auditoria, Base):
    """Prazo interno e legal (dia do mês) de encerramento do MIT, valendo a partir de `competencia` (check B4)."""
    __tablename__ = "gestao_mit_prazos"
    __table_args__ = (UniqueConstraint("competencia", name="uq_gestao_mit_prazos"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    competencia: Mapped[str] = mapped_column(String(7))
    dia_limite_interno: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dia_limite_legal: Mapped[int | None] = mapped_column(Integer, nullable=True)
