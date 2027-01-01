"""Tabelas do módulo de Planejamento e Gestão de Atividades (ampliação da Gestão Operacional, Fase 1):
catálogo canônico de atividades, perfis de empresa e exceções pontuais por empresa.

Mesmas convenções de `models/gestao.py`: mixin `_Auditoria`, `empresa`/`empresa_nome` como snapshot do Focco
(nunca FK), sem enum de banco (sempre `String` + `Literal` no Pydantic, ver `schemas_gestao_planejamento.py`).

Regra de vencimento (prazo legal/interno) é guardada como JSON validado em coluna `Text`:
`NULL` = não informado nesta camada (herda da camada de cima); um JSON presente, inclusive `{"tipo": "nenhum"}`,
é uma decisão explícita desta camada. Os campos de sobrescrita de `GestaoPerfilAtividade`/
`GestaoEmpresaAtivExcecao` usam `Boolean` nullable (tri-state) pela mesma razão: `NULL` herda, `True`/`False`
sobrescreve.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.gestao import _Auditoria


class GestaoAtivModelo(_Auditoria, Base):
    """Atividade canônica (modelo reutilizável, não uma execução) — catálogo de obrigações legais e rotinas
    internas. `vinculo_modulo_legado` só indica QUE TIPO de módulo legado esta atividade representa (o vínculo
    por empresa é da Fase 3, `gestao_vinculos_legado`)."""
    __tablename__ = "gestao_ativ_modelos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo: Mapped[str] = mapped_column(String(40), unique=True)
    nome: Mapped[str] = mapped_column(String(200))
    descricao: Mapped[str] = mapped_column(Text, default="", server_default="")
    departamento: Mapped[str] = mapped_column(String(60), default="", server_default="")
    tipo: Mapped[str] = mapped_column(String(20))  # legal | interna
    periodicidade: Mapped[str] = mapped_column(String(20))  # diaria|semanal|quinzenal|mensal|bimestral|trimestral|semestral|anual|personalizada|eventual
    regra_interna_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    regra_legal_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Deslocamento de mês (0 = mesmo mês da competência, 1 = mês seguinte, 2 = segundo mês seguinte...) aplicado
    # pelo motor de vencimento (`vencimento_service.mes_deslocado`) antes de resolver a regra de cada prazo.
    deslocamento_mes_legal: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    deslocamento_mes_interno: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    calendario_interno_id: Mapped[str | None] = mapped_column(ForeignKey("gestao_calendarios.id"), nullable=True)
    calendario_legal_id: Mapped[str | None] = mapped_column(ForeignKey("gestao_calendarios.id"), nullable=True)
    responsavel_padrao: Mapped[str] = mapped_column(String(255), default="", server_default="")
    revisor_padrao: Mapped[str] = mapped_column(String(255), default="", server_default="")
    revisao_obrigatoria: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    evidencia_obrigatoria: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # Quando True, a geração da prévia cria uma ocorrência por `GestaoEmpresaEstabelecimento` cadastrado da
    # empresa (em vez de uma por empresa) — obrigação entregue por filial, ex.: SPED ICMS/IPI.
    por_estabelecimento: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # Quando True, o checklist de cada ocorrência é montado a partir de `GestaoPrefeitura` (todas as ativas),
    # em vez do template fixo em `GestaoAtivChecklistItem` — ex.: Encerramento de ISS, uma linha por prefeitura.
    checklist_prefeituras: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    referencia_normativa: Mapped[str] = mapped_column(Text, default="", server_default="")
    vinculo_modulo_legado: Mapped[str] = mapped_column(String(30), default="", server_default="")
    vigencia_inicio: Mapped[str] = mapped_column(String(10), default="", server_default="")
    vigencia_fim: Mapped[str] = mapped_column(String(10), default="", server_default="")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoAtivChecklistItem(Base):
    """Item de checklist do modelo (instanciado na ocorrência quando o planejamento é liberado — Fase 4)."""
    __tablename__ = "gestao_ativ_checklist_itens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"), index=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    texto: Mapped[str] = mapped_column(String(300))
    obrigatorio: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoAtivDependencia(Base):
    """Predecessora de um modelo (ciclo verificado no service — não é checável por constraint SQL)."""
    __tablename__ = "gestao_ativ_dependencias"
    __table_args__ = (UniqueConstraint("modelo_id", "depende_de_modelo_id", name="uq_gestao_ativ_dependencias"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"), index=True)
    depende_de_modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id", ondelete="CASCADE"))
    obrigatoria: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoPrefeitura(_Auditoria, Base):
    """Catálogo global de prefeituras — alimenta o checklist de modelos `checklist_prefeituras` (ex.:
    Encerramento de ISS: uma linha por prefeitura ativa, marcada manualmente todo mês conforme movimentou)."""
    __tablename__ = "gestao_prefeituras"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(150))
    uf: Mapped[str] = mapped_column(String(2), default="", server_default="")
    ativa: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoEmpresaPrefeitura(Base):
    """Prefeituras onde uma empresa presta serviço (ex.: ISS) — seleção por empresa dentro do catálogo global
    de `GestaoPrefeitura`, usada por `gestao_planejamento_service.gravar_e_gerar_prefeituras_empresa` para
    montar o checklist de uma ocorrência `checklist_prefeituras` só com as cidades relevantes para aquela
    empresa, em vez do cadastro inteiro. `empresa` é a mesma `chave` de `GestaoEmpresa`, sem FK (mesmo padrão
    do resto do sistema)."""
    __tablename__ = "gestao_empresa_prefeituras"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    prefeitura_id: Mapped[int] = mapped_column(ForeignKey("gestao_prefeituras.id", ondelete="CASCADE"))

    __table_args__ = (UniqueConstraint("empresa", "prefeitura_id"),)


class GestaoPerfil(_Auditoria, Base):
    """Perfil de empresa (ex.: Simples Nacional – Comércio): catálogo de atividades aplicáveis com herança
    opcional de configuração (ver `GestaoPerfilAtividade`). `regime_tributario` marca este perfil como o
    perfil oficial de um regime (Simples Nacional/Lucro Presumido/Lucro Real, no máximo um perfil por regime,
    validado no service): empresas com aquele regime são vinculadas a ele automaticamente
    (`gestao_empresas_service.sincronizar_perfil_do_regime`), sem deixar de poder ter outros perfis manuais."""
    __tablename__ = "gestao_perfis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo: Mapped[str] = mapped_column(String(40), unique=True)
    nome: Mapped[str] = mapped_column(String(160))
    descricao: Mapped[str] = mapped_column(Text, default="", server_default="")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    regime_tributario: Mapped[str | None] = mapped_column(String(30), nullable=True)


class GestaoPerfilAtividade(_Auditoria, Base):
    """Vínculo de uma atividade a um perfil, com sobrescrita opcional (campo `NULL` = herda do modelo).
    `aplicavel` tri-state: `NULL` segue o modelo (sempre ativo nele), `False` exclui explicitamente do perfil."""
    __tablename__ = "gestao_perfil_atividades"
    __table_args__ = (UniqueConstraint("perfil_id", "modelo_id", name="uq_gestao_perfil_atividades"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    perfil_id: Mapped[int] = mapped_column(ForeignKey("gestao_perfis.id", ondelete="CASCADE"), index=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id"), index=True)
    aplicavel: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    periodicidade: Mapped[str | None] = mapped_column(String(20), nullable=True)
    regra_interna_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    regra_legal_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    deslocamento_mes_legal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    deslocamento_mes_interno: Mapped[int | None] = mapped_column(Integer, nullable=True)
    calendario_interno_id: Mapped[str | None] = mapped_column(ForeignKey("gestao_calendarios.id"), nullable=True)
    calendario_legal_id: Mapped[str | None] = mapped_column(ForeignKey("gestao_calendarios.id"), nullable=True)
    responsavel_padrao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revisor_padrao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revisao_obrigatoria: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    evidencia_obrigatoria: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class GestaoEmpresaPerfil(_Auditoria, Base):
    """Empresa ↔ perfil, com vigência (uma empresa pode ter mais de um perfil — N linhas). `status`: "pendente"
    (sugerido pela sincronização automática de regime, aguardando decisão do gestor — nunca entra na resolução
    de hierarquia nem na geração da prévia), "vinculada" (confirmado — manual já nasce assim) ou "nao_aplica"
    (rejeitado explicitamente: a automação nunca mais sugere esse par empresa+perfil)."""
    __tablename__ = "gestao_empresa_perfis"
    __table_args__ = (UniqueConstraint("empresa", "perfil_id", "vigencia_inicio", name="uq_gestao_empresa_perfis"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    perfil_id: Mapped[int] = mapped_column(ForeignKey("gestao_perfis.id"), index=True)
    vigencia_inicio: Mapped[str] = mapped_column(String(10), default="", server_default="")
    vigencia_fim: Mapped[str] = mapped_column(String(10), default="", server_default="")
    status: Mapped[str] = mapped_column(String(15), default="vinculada", server_default="vinculada")


class GestaoEmpresaAtivExcecao(_Auditoria, Base):
    """Exceção específica de uma empresa para uma atividade — prioridade mais alta que o perfil. Mesmo padrão
    tri-state de `GestaoPerfilAtividade`."""
    __tablename__ = "gestao_empresa_ativ_excecoes"
    __table_args__ = (UniqueConstraint("empresa", "modelo_id", "vigencia_inicio", name="uq_gestao_empresa_ativ_excecoes"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id"), index=True)
    aplicavel: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    periodicidade: Mapped[str | None] = mapped_column(String(20), nullable=True)
    regra_interna_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    regra_legal_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    deslocamento_mes_legal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    deslocamento_mes_interno: Mapped[int | None] = mapped_column(Integer, nullable=True)
    calendario_interno_id: Mapped[str | None] = mapped_column(ForeignKey("gestao_calendarios.id"), nullable=True)
    calendario_legal_id: Mapped[str | None] = mapped_column(ForeignKey("gestao_calendarios.id"), nullable=True)
    responsavel_padrao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revisor_padrao: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revisao_obrigatoria: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    evidencia_obrigatoria: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    vigencia_inicio: Mapped[str] = mapped_column(String(10), default="", server_default="")
    vigencia_fim: Mapped[str] = mapped_column(String(10), default="", server_default="")
    motivo: Mapped[str] = mapped_column(Text, default="", server_default="")


class GestaoEmpresaParcelamento(_Auditoria, Base):
    """Parcelamento de uma empresa para uma atividade (ex.: Parcelamento do Simples Nacional) — só
    `total_parcelas`/`mes_inicio`, para a tela calcular quantas já foram pagas e quantas faltam sem exigir
    atualização manual todo mês. Uma linha por (empresa, modelo); trocar de parcelamento (nº novo) edita a
    mesma linha — não há necessidade de histórico aqui, diferente de `GestaoEmpresaAtivExcecao`."""
    __tablename__ = "gestao_empresa_parcelamentos"
    __table_args__ = (UniqueConstraint("empresa", "modelo_id", name="uq_gestao_empresa_parcelamentos"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id"), index=True)
    numero_parcelamento: Mapped[str] = mapped_column(String(30), default="", server_default="")
    total_parcelas: Mapped[int] = mapped_column(Integer)
    mes_inicio: Mapped[str] = mapped_column(String(7))
    observacoes: Mapped[str] = mapped_column(Text, default="", server_default="")


# =================================================================================================
# Fase 2 — Planejamento mensal + "De Acordo": um planejamento por competência (cobre todas as
# empresas); itens são a prévia mutável (pré-aprovação); ocorrências só existem após a liberação —
# a separação física entre as duas tabelas é o que torna estrutural (não só comportamental) a
# garantia "prévia não cria tarefa executável antes da liberação" (seção 11 da especificação).
# =================================================================================================
class GestaoPlanejamento(Base):
    """Um por competência (mês planejado), cobrindo todas as empresas — a aprovação é em lote sobre o
    conjunto inteiro, não por empresa (seção 10.3: "empresas contempladas" é uma coluna da tela, não
    o escopo do planejamento)."""
    __tablename__ = "gestao_planejamentos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    competencia: Mapped[str] = mapped_column(String(7), unique=True)
    situacao: Mapped[str] = mapped_column(String(20), default="em_elaboracao", server_default="em_elaboracao")
    # Começa em 0: a primeira versão registrada (na primeira transição de estado) já é a 1.
    versao_atual: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    gerado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    gerado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    submetido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submetido_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    aprovado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    liberado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    liberado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    observacao: Mapped[str] = mapped_column(Text, default="", server_default="")


class GestaoPlanejamentoVersao(Base):
    """Snapshot imutável de uma transição de estado (submissão/aprovação/devolução/versão complementar) —
    histórico de aprovação, que o mixin `_Auditoria` (só último editor) não cobre."""
    __tablename__ = "gestao_planejamento_versoes"
    __table_args__ = (UniqueConstraint("planejamento_id", "versao", name="uq_gestao_planejamento_versoes"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    planejamento_id: Mapped[int] = mapped_column(ForeignKey("gestao_planejamentos.id", ondelete="CASCADE"), index=True)
    versao: Mapped[int] = mapped_column(Integer)
    situacao_resultante: Mapped[str] = mapped_column(String(20))
    motivo: Mapped[str] = mapped_column(Text, default="", server_default="")
    snapshot_json: Mapped[str] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    criado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")


class GestaoPlanejamentoItem(_Auditoria, Base):
    """Ocorrência proposta na prévia — mutável enquanto o planejamento está em elaboração/ajuste.
    `UniqueConstraint` é a chave de idempotência: reexecutar a geração faz upsert, nunca duplica."""
    __tablename__ = "gestao_planejamento_itens"
    __table_args__ = (UniqueConstraint("planejamento_id", "modelo_id", "empresa", "competencia_referencia",
                                        "estabelecimento_apelido", name="uq_gestao_planejamento_itens"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    planejamento_id: Mapped[int] = mapped_column(ForeignKey("gestao_planejamentos.id", ondelete="CASCADE"), index=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id"), index=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    # Competência de origem da ocorrência — pode ser anterior ao mês planejado (trimestral/anual/deslocada).
    competencia_referencia: Mapped[str] = mapped_column(String(7))
    # Snapshot (nunca FK, mesmo padrão de `empresa_nome`) — vazio, salvo quando o modelo é `por_estabelecimento`.
    estabelecimento_apelido: Mapped[str] = mapped_column(String(60), default="", server_default="")
    prazo_legal_nominal: Mapped[str] = mapped_column(String(10), default="", server_default="")
    prazo_legal_efetivo: Mapped[str] = mapped_column(String(10), default="", server_default="")
    prazo_interno_nominal: Mapped[str] = mapped_column(String(10))
    prazo_interno_efetivo: Mapped[str] = mapped_column(String(10))
    origem_regra_json: Mapped[str] = mapped_column(Text, default="", server_default="")
    responsavel: Mapped[str] = mapped_column(String(255), default="", server_default="")
    revisor: Mapped[str] = mapped_column(String(255), default="", server_default="")
    conflito: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    conflito_detalhe: Mapped[str] = mapped_column(Text, default="", server_default="")
    duplicado_de_item_id: Mapped[int | None] = mapped_column(ForeignKey("gestao_planejamento_itens.id"), nullable=True)
    excecao_pontual_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    ajuste_manual: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class GestaoOcorrencia(_Auditoria, Base):
    """Tarefa efetivamente executável — criada só na liberação do planejamento (nunca antes).

    Atraso NÃO é persistido — é condição calculada em toda leitura (`prazo_interno_efetivo < hoje` e situação
    ainda aberta). `revisao_status` só é relevante quando `modelo.revisao_obrigatoria`; conclusão fica bloqueada
    até `revisao_status == "aceita"` nesse caso."""
    __tablename__ = "gestao_ocorrencias"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    planejamento_item_id: Mapped[int] = mapped_column(ForeignKey("gestao_planejamento_itens.id"), unique=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id"), index=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    empresa_nome: Mapped[str] = mapped_column(String(255), default="", server_default="")
    competencia_referencia: Mapped[str] = mapped_column(String(7))
    estabelecimento_apelido: Mapped[str] = mapped_column(String(60), default="", server_default="")
    prazo_legal_efetivo: Mapped[str] = mapped_column(String(10), default="", server_default="")
    prazo_interno_efetivo: Mapped[str] = mapped_column(String(10))
    responsavel: Mapped[str] = mapped_column(String(255), default="", server_default="", index=True)
    revisor: Mapped[str] = mapped_column(String(255), default="", server_default="")
    situacao: Mapped[str] = mapped_column(String(20), default="pendente", server_default="pendente")
    # Fase 4 (ALTER aditivo — ver migration 0007):
    revisao_status: Mapped[str] = mapped_column(String(20), default="", server_default="")
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    concluida_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    observacao: Mapped[str] = mapped_column(Text, default="", server_default="")


class GestaoOcorrenciaDependencia(Base):
    """Predecessora de uma ocorrência (instância, não do modelo) — ciclo verificado no service via DFS."""
    __tablename__ = "gestao_ocorrencia_dependencias"
    __table_args__ = (UniqueConstraint("ocorrencia_id", "predecessora_ocorrencia_id", name="uq_gestao_ocorrencia_dependencias"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ocorrencia_id: Mapped[int] = mapped_column(ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"), index=True)
    predecessora_ocorrencia_id: Mapped[int] = mapped_column(ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"))
    obrigatoria: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class GestaoOcorrenciaChecklist(Base):
    """Item de checklist da ocorrência, instanciado do template do modelo (`GestaoAtivChecklistItem`) na
    liberação do planejamento — editar o checklist do catálogo depois não afeta ocorrências já liberadas."""
    __tablename__ = "gestao_ocorrencia_checklist"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ocorrencia_id: Mapped[int] = mapped_column(ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"), index=True)
    modelo_item_id: Mapped[int | None] = mapped_column(ForeignKey("gestao_ativ_checklist_itens.id"), nullable=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    texto: Mapped[str] = mapped_column(String(300))
    obrigatorio: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    concluido: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    concluido_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    concluido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    iniciado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    iniciado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GestaoEvidencia(Base):
    """Evidência de uma ocorrência — referência textual/link, podendo ter arquivos anexados (`GestaoAnexo`,
    Fase 6 — comprovação fiscal)."""
    __tablename__ = "gestao_evidencias"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ocorrencia_id: Mapped[int] = mapped_column(ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"), index=True)
    descricao: Mapped[str] = mapped_column(String(300))
    referencia: Mapped[str] = mapped_column(String(500), default="", server_default="")
    enviado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    enviado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GestaoAnexo(Base):
    """Arquivo anexado a uma evidência. `tipo_documento_codigo` só é preenchido quando o upload é feito
    informando o código de um tipo de documento configurado no motor de validação (`GestaoTipoDocumento`,
    ver `models/gestao_validacao.py`) — sem FK de propósito (mesmo padrão de referência solta do resto do
    sistema, ex. `responsavel`): o motor de validação é lido pelo código, não pelo id. `versao` é por
    (evidencia_id, tipo_documento_codigo) — um novo upload do MESMO tipo de documento na MESMA evidência cria
    uma nova versão em vez de substituir a anterior (histórico de retificações, F1 do pedido de validação do
    MIT). `hash_sha256` permite detectar o mesmo arquivo reaproveitado numa empresa/competência diferente."""
    __tablename__ = "gestao_anexos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evidencia_id: Mapped[int] = mapped_column(ForeignKey("gestao_evidencias.id", ondelete="CASCADE"), index=True)
    tipo_documento_codigo: Mapped[str] = mapped_column(String(40), default="", server_default="")
    nome_original: Mapped[str] = mapped_column(String(255))
    mime_tipo: Mapped[str] = mapped_column(String(120), default="", server_default="")
    tamanho_bytes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    hash_sha256: Mapped[str] = mapped_column(String(64), index=True)
    caminho: Mapped[str] = mapped_column(String(500))
    versao: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    enviado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
    enviado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GestaoMapeamentoLegado(_Auditoria, Base):
    """De-para cadastrado manualmente (nunca por descrição): qual registro legado corresponde a uma atividade
    do catálogo para uma empresa. `registro_legado_id` é texto para acomodar tanto ids numéricos (atividade
    fiscal, certificado, processo, intimação) quanto a conta do plano de contas (balancete)."""
    __tablename__ = "gestao_mapeamento_legado"
    __table_args__ = (UniqueConstraint("empresa", "modelo_id", name="uq_gestao_mapeamento_legado"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    empresa: Mapped[str] = mapped_column(String(20), index=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("gestao_ativ_modelos.id"), index=True)
    modulo_legado: Mapped[str] = mapped_column(String(30))
    registro_legado_id: Mapped[str] = mapped_column(String(40))


class GestaoVinculoLegado(Base):
    """Um por ocorrência, criado na liberação do planejamento a partir do mapeamento cadastrado. Vínculo
    estritamente unidirecional (legado → novo): só o service de sincronização lê os services legados; nenhum
    código do legado lê ou escreve aqui. `chave_logica` inclui a competência para desambiguar entre as muitas
    conclusões ao longo do tempo do mesmo registro legado recorrente (vazia para módulos não recorrentes:
    processo Tramita, intimação)."""
    __tablename__ = "gestao_vinculos_legado"
    __table_args__ = (UniqueConstraint("modulo_legado", "registro_legado_id", "chave_logica", name="uq_gestao_vinculos_legado"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ocorrencia_id: Mapped[int] = mapped_column(ForeignKey("gestao_ocorrencias.id", ondelete="CASCADE"), unique=True)
    modulo_legado: Mapped[str] = mapped_column(String(30))
    registro_legado_id: Mapped[str] = mapped_column(String(40))
    chave_logica: Mapped[str] = mapped_column(String(300))
    sincronizado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    situacao_legado_snapshot: Mapped[str] = mapped_column(String(60), default="", server_default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GestaoHistoricoEvento(Base):
    """Auditoria genérica de eventos do módulo de Planejamento (reutilizada pelas fases seguintes)."""
    __tablename__ = "gestao_historico_eventos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entidade_tipo: Mapped[str] = mapped_column(String(30), index=True)
    entidade_id: Mapped[int] = mapped_column(Integer, index=True)
    evento: Mapped[str] = mapped_column(String(60))
    detalhe: Mapped[str] = mapped_column(Text, default="", server_default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    criado_por: Mapped[str] = mapped_column(String(255), default="", server_default="")
