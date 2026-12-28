"""Tabelas da Gestão Operacional: certificados digitais, atividades fiscais recorrentes (com o histórico de
conclusões), obrigações fiscais, processos Tramita, intimações fiscais e o fechamento do balancete (situação de
cada conta analítica por empresa e mês, com prazo e responsável que valem a partir de uma competência).

- empresa = chave da empresa no Focco (código da matriz, matriz + filiais pela raiz do CNPJ), como nas
  Demonstrações; `empresa_nome` guarda o nome da época, para a tela não depender do Focco no ar.
- responsavel = login de um usuário ativo da Central de Acesso.
- conta = código do plano do Focco (o nível 5 é a analítica; os códigos de cima são prefixos dela);
  `conta_nome` guarda a descrição da época.
Datas em texto «AAAA-MM-DD» e competências «AAAA-MM». O calendário de dias não úteis (prazo em dia útil) é
próprio deste sistema: `gestao_calendarios` / `gestao_calendario_dias`.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class _Auditoria:
    alterado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    alterado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")


class GestaoEmpresa(_Auditoria, Base):
    """Cadastro central de empresas: as do grupo que fecham balancete no Focco (`origem='focco'`), as que
    operam pelo TopManager e não entram no Focco (`origem='topmanager'`) e as de fora do grupo cadastradas à
    mão (`origem='avulsa'`). `chave` é o mesmo código usado como `empresa` em toda a Gestão Operacional (string
    solta, sem FK) — para `origem='focco'` é o código do Focco; para `origem='topmanager'` e `origem='avulsa'`
    é mintado numa faixa alta reservada (`topmanager_service.FAIXA_TOPMANAGER` / `gestao_empresas_service.
    _FAIXA_AVULSA`, nunca colidem entre si nem com um código real do Focco, e continuam passando nos mesmos
    regex `^\\d{1,20}$` usados em todo o sistema). `regime_tributario` é cadastrado aqui manualmente (Simples
    Nacional / Lucro Presumido / Lucro Real) e dirige a atribuição automática a um `GestaoPerfil` marcado como
    o perfil daquele regime (`gestao_empresas_service.sincronizar_perfil_do_regime`)."""
    __tablename__ = "gestao_empresas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chave: Mapped[str] = mapped_column(String(20), unique=True)
    origem: Mapped[str] = mapped_column(String(10))  # focco | topmanager | avulsa
    nome: Mapped[str] = mapped_column(String(255))
    cnpj: Mapped[str] = mapped_column(String(18), default="", server_default="")
    regime_tributario: Mapped[str | None] = mapped_column(String(30), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    obs: Mapped[str] = mapped_column(Text, default="", server_default="")


class GestaoValorLista(_Auditoria, Base):
    """Cadastro genérico de valores de combobox (busca + criar na hora): uma linha por `categoria` (ex.:
    "departamento", "referencia_normativa", "orgao") + `valor`. Serve de sugestão para campos que continuam
    sendo texto solto nos registros (sem FK) — excluir aqui só remove de verdade quem nunca foi usado; quem já
    está em uso vira `ativo=False` (some das sugestões, preserva os registros antigos)."""
    __tablename__ = "gestao_valores_lista"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    categoria: Mapped[str] = mapped_column(String(30))
    valor: Mapped[str] = mapped_column(String(255))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoObrigacao(_Auditoria, Base):
    """Obrigação fiscal do cadastro (EFD ICMS/IPI, DCTFWeb…), usada pelas atividades fiscais."""
    __tablename__ = "gestao_obrigacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(200))
    esfera: Mapped[str] = mapped_column(String(20))  # Federal | Estadual | Municipal


class GestaoCertificado(_Auditoria, Base):
    __tablename__ = "gestao_certificados"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    nome: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(10))  # A1 | A3 | Outro
    validade: Mapped[str] = mapped_column(String(10))
    responsavel: Mapped[str] = mapped_column(String(255), index=True)
    obs: Mapped[str] = mapped_column(Text, default="", server_default="")


class GestaoAtividade(_Auditoria, Base):
    """Atividade fiscal recorrente (de uma obrigação do cadastro). `proximo_vencimento` anda a cada conclusão;
    `dia_ancora` é o dia do primeiro vencimento (o dia 31 volta a ser 31 depois de fevereiro). O lado contábil é
    o fechamento do balancete (tabelas `gestao_bal_*`)."""
    __tablename__ = "gestao_atividades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    descricao: Mapped[str] = mapped_column(Text)
    obrigacao_id: Mapped[int] = mapped_column(ForeignKey("gestao_obrigacoes.id"))
    responsavel: Mapped[str] = mapped_column(String(255), index=True)
    periodicidade: Mapped[str] = mapped_column(String(20))
    primeiro_vencimento: Mapped[str] = mapped_column(String(10))
    proximo_vencimento: Mapped[str] = mapped_column(String(10))
    dia_ancora: Mapped[int] = mapped_column(Integer)
    obs: Mapped[str] = mapped_column(Text, default="", server_default="")


class GestaoConclusao(Base):
    """Ocorrência concluída: o vencimento original, quando e quem concluiu."""
    __tablename__ = "gestao_conclusoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    atividade_id: Mapped[int] = mapped_column(ForeignKey("gestao_atividades.id", ondelete="CASCADE"), index=True)
    vencimento: Mapped[str] = mapped_column(String(10))
    concluido_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    concluido_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    obs: Mapped[str] = mapped_column(Text, default="", server_default="")


class GestaoProcesso(_Auditoria, Base):
    """Processo no Tramita: número/protocolo, assunto, próximo prazo e situação."""
    __tablename__ = "gestao_processos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    numero: Mapped[str] = mapped_column(String(80))
    assunto: Mapped[str] = mapped_column(Text)
    prazo: Mapped[str] = mapped_column(String(10), default="", server_default="")
    situacao: Mapped[str] = mapped_column(String(30))
    responsavel: Mapped[str] = mapped_column(String(255), index=True)
    obs: Mapped[str] = mapped_column(Text, default="", server_default="")


class GestaoIntimacao(_Auditoria, Base):
    """Intimação fiscal: órgão, número, assunto, data da ciência, prazo de resposta e situação."""
    __tablename__ = "gestao_intimacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    orgao: Mapped[str] = mapped_column(String(120))
    numero: Mapped[str] = mapped_column(String(80))
    assunto: Mapped[str] = mapped_column(Text)
    ciencia: Mapped[str] = mapped_column(String(10))
    prazo: Mapped[str] = mapped_column(String(10))
    situacao: Mapped[str] = mapped_column(String(30))
    responsavel: Mapped[str] = mapped_column(String(255), index=True)
    obs: Mapped[str] = mapped_column(Text, default="", server_default="")


# ---------------------------------------------------------------- fechamento do balancete ----
class GestaoBalPrazo(_Auditoria, Base):
    """Prazo de fechamento do balancete: o Nº dia útil do mês seguinte à competência, valendo a partir de
    `competencia`. `conta` vazia = prazo geral (com o calendário de dias não úteis); conta de qualquer nível =
    exceção para ela e as de baixo. `dia_util` vazio numa conta = volta a seguir a regra de cima."""
    __tablename__ = "gestao_bal_prazos"
    __table_args__ = (UniqueConstraint("conta", "competencia", name="uq_gestao_bal_prazos"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conta: Mapped[str] = mapped_column(String(20), default="", server_default="")
    conta_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    competencia: Mapped[str] = mapped_column(String(7))
    dia_util: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Só no prazo geral: id do calendário de dias não úteis ('' = o que cobre o mês).
    calendario: Mapped[str] = mapped_column(String(40), default="", server_default="")


class GestaoBalResponsavel(_Auditoria, Base):
    """Responsável pelas contas a partir de `competencia` (pode mudar mês a mês). `conta` vazia = geral;
    `empresa` vazia = todas. `responsavel` vazio = volta a seguir a regra de cima."""
    __tablename__ = "gestao_bal_responsaveis"
    __table_args__ = (UniqueConstraint("empresa", "conta", "competencia", name="uq_gestao_bal_responsaveis"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), default="", server_default="")
    conta: Mapped[str] = mapped_column(String(20), default="", server_default="")
    conta_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    competencia: Mapped[str] = mapped_column(String(7))
    responsavel: Mapped[str] = mapped_column(String(255), default="", server_default="")


class GestaoBalSituacao(_Auditoria, Base):
    """Situação de uma conta analítica no fechamento do mês: ok | andamento | na | pendente_terceiros (sem linha
    = pendente). `alterado_por` / `alterado_em` = quem marcou e quando; para `pendente_terceiros`, `obs` guarda o
    motivo da pendência e `pendencia_resolvida_em` é gravado quando a conta sai dessa situação para outra."""
    __tablename__ = "gestao_bal_situacoes"
    __table_args__ = (UniqueConstraint("empresa", "competencia", "conta", name="uq_gestao_bal_situacoes"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20))
    competencia: Mapped[str] = mapped_column(String(7))
    conta: Mapped[str] = mapped_column(String(20))
    situacao: Mapped[str] = mapped_column(String(20))
    obs: Mapped[str] = mapped_column(Text, default="", server_default="")
    pendencia_resolvida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------- calendário de dias não úteis ----
class GestaoCalendario(_Auditoria, Base):
    """Calendário de dias não úteis (sábados e domingos são automáticos). `inicio`/`fim` = competências em que
    vale; o prazo geral do balancete escolhe um, ou usa o primeiro que cobre o mês.

    `base_calendario_id`/`jurisdicao` (Planejamento de Atividades, Fase 1): permitem compor calendários em
    camada (nacional → estadual → municipal) sem tabela nova — um calendário pode herdar os dias não úteis de
    uma base e só acrescentar os seus. Nos calendários já existentes ficam `NULL`/`""`, sem nenhum efeito."""
    __tablename__ = "gestao_calendarios"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    nome: Mapped[str] = mapped_column(String(160))
    inicio: Mapped[str] = mapped_column(String(7), default="", server_default="")
    fim: Mapped[str] = mapped_column(String(7), default="", server_default="")
    descricao: Mapped[str] = mapped_column(Text, default="", server_default="")
    base_calendario_id: Mapped[str | None] = mapped_column(ForeignKey("gestao_calendarios.id"), nullable=True)
    jurisdicao: Mapped[str] = mapped_column(String(30), default="", server_default="")


class GestaoCalendarioDia(Base):
    """Feriado ou dia não útil de um calendário."""
    __tablename__ = "gestao_calendario_dias"

    calendario_id: Mapped[str] = mapped_column(ForeignKey("gestao_calendarios.id", ondelete="CASCADE"), primary_key=True)
    data: Mapped[str] = mapped_column(String(10), primary_key=True)
    descricao: Mapped[str] = mapped_column(String(255), default="", server_default="")
    tipo: Mapped[str] = mapped_column(String(60), default="Dia não útil", server_default="Dia não útil")
