"""Planejamento de Atividades › Planejamento mensal + "De Acordo" (Fase 2).

Um planejamento por competência, cobrindo todas as empresas — a aprovação é em lote sobre o conjunto inteiro.
Ciclo: não gerado (sem linha) → em_elaboracao → aguardando_aprovacao → aprovado → liberado → encerrado, com
devolução → em_ajuste → nova submissão. A prévia (itens) é mutável até a liberação; `gestao_ocorrencias` só
passa a existir na liberação — prévia nunca cria tarefa executável antes dela (seção 11 da especificação).

Geração da prévia: para cada empresa com perfil/exceção aplicável e cada atividade candidata, calcula a
competência de referência cujo prazo interno efetivo cai no mês planejado (considerando o passo de meses da
periodicidade a partir de uma âncora — `vigencia_inicio` da atividade, ou o próprio mês se não houver vigência
cadastrada) e delega o cálculo de datas a `gestao_catalogo_service.calcular_ocorrencia` (mesmo motor da
pré-visualização da Fase 1). `vigencia_inicio`/`vigencia_fim` também funcionam como piso/teto: uma competência
de referência fora desse intervalo nunca gera candidato, mesmo em periodicidade mensal (onde o ciclo por si só
sempre bate). **Limitação conhecida**: o deslocamento de mês usado para achar a competência
candidata é sempre o do modelo bruto (não o eventualmente sobrescrito por perfil/empresa); se a sobrescrita
mudar o deslocamento, o item fica de fora da prévia daquele mês (detectado e descartado, não gerado errado).
Periodicidades sub-mensais (diária/semanal/quinzenal) geram no máximo uma ocorrência agregada por mês — não há
chave para múltiplas ocorrências no mesmo mês nesta fase (mesma limitação reconhecida na seção 11 da
especificação); "eventual" nunca entra na geração automática.
"""
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gestao_planejamento import (
    GestaoAtivChecklistItem, GestaoAtivModelo, GestaoEmpresaPrefeitura, GestaoOcorrencia, GestaoOcorrenciaChecklist,
    GestaoPlanejamento, GestaoPlanejamentoItem, GestaoPlanejamentoVersao, GestaoPrefeitura,
)
from app.schemas_gestao_planejamento import (
    EmpresaPrefeiturasResultado, PlanejamentoExclusaoResultado, PlanejamentoItem, PlanejamentoMensal,
)
from app.services import gestao_catalogo_service as cat
from app.services import gestao_empresas_service as emp_svc
from app.services import gestao_service as gs
from app.services.gestao_service import NaoEncontrado, RegraGestao
from app.services.vencimento_service import mes_deslocado

PASSO_MESES = {
    "mensal": 1, "bimestral": 2, "trimestral": 3, "semestral": 6, "anual": 12,
    "diaria": 1, "semanal": 1, "quinzenal": 1, "personalizada": 1,
}


def _no_ciclo(modelo: GestaoAtivModelo, competencia: str) -> bool:
    passo = PASSO_MESES.get(modelo.periodicidade, 1)
    if passo <= 1:
        return True
    ancora_str = modelo.vigencia_inicio[:7] if modelo.vigencia_inicio else competencia
    ancora = int(ancora_str[:4]) * 12 + int(ancora_str[5:7])
    atual = int(competencia[:4]) * 12 + int(competencia[5:7])
    return (atual - ancora) % passo == 0


def _competencia_candidata(modelo: GestaoAtivModelo, mes_planejado: str) -> str | None:
    if modelo.periodicidade == "eventual":
        return None
    candidata = mes_deslocado(mes_planejado, -modelo.deslocamento_mes_interno)
    if modelo.vigencia_inicio and candidata < modelo.vigencia_inicio[:7]:
        return None
    if modelo.vigencia_fim and candidata > modelo.vigencia_fim[:7]:
        return None
    return candidata if _no_ciclo(modelo, candidata) else None


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _obter(db: Session, competencia: str) -> GestaoPlanejamento:
    pl = db.execute(select(GestaoPlanejamento).where(GestaoPlanejamento.competencia == competencia)).scalars().first()
    if pl is None:
        raise NaoEncontrado(f"Não há planejamento gerado para {competencia}.")
    return pl


def _planejamento_out(db: Session, pl: GestaoPlanejamento) -> PlanejamentoMensal:
    itens = db.execute(select(GestaoPlanejamentoItem).where(GestaoPlanejamentoItem.planejamento_id == pl.id)).scalars().all()
    return PlanejamentoMensal(
        id=pl.id, competencia=pl.competencia, situacao=pl.situacao, versaoAtual=pl.versao_atual,
        geradoEm=_iso(pl.gerado_em), geradoPor=pl.gerado_por, submetidoEm=_iso(pl.submetido_em), submetidoPor=pl.submetido_por,
        aprovadoEm=_iso(pl.aprovado_em), aprovadoPor=pl.aprovado_por, liberadoEm=_iso(pl.liberado_em), liberadoPor=pl.liberado_por,
        observacao=pl.observacao, totalItens=len(itens), totalConflitos=sum(1 for i in itens if i.conflito),
        empresas=sorted({i.empresa for i in itens}),
    )


def obter_planejamento(db: Session, competencia: str) -> PlanejamentoMensal:
    return _planejamento_out(db, _obter(db, competencia))


def listar_itens(db: Session, competencia: str) -> list[PlanejamentoItem]:
    pl = _obter(db, competencia)
    nomes = {m.id: m.nome for m in db.execute(select(GestaoAtivModelo)).scalars()}
    itens = db.execute(select(GestaoPlanejamentoItem).where(GestaoPlanejamentoItem.planejamento_id == pl.id)
                       .order_by(GestaoPlanejamentoItem.empresa, GestaoPlanejamentoItem.prazo_interno_efetivo)).scalars()
    return [PlanejamentoItem(
        id=i.id, modeloId=i.modelo_id, modeloNome=nomes.get(i.modelo_id, ""), empresa=i.empresa, empresaNome=i.empresa_nome,
        competenciaReferencia=i.competencia_referencia, estabelecimentoApelido=i.estabelecimento_apelido,
        prazoLegalNominal=i.prazo_legal_nominal, prazoLegalEfetivo=i.prazo_legal_efetivo,
        prazoInternoNominal=i.prazo_interno_nominal, prazoInternoEfetivo=i.prazo_interno_efetivo, responsavel=i.responsavel,
        revisor=i.revisor, conflito=i.conflito, conflitoDetalhe=i.conflito_detalhe, ajusteManual=i.ajuste_manual,
    ) for i in itens]


def _upsert_item(db: Session, pl: GestaoPlanejamento, modelo: GestaoAtivModelo, empresa_chave: str, empresa_nome: str,
                  comp_ref: str, calc: "cat.OcorrenciaCalculada", usuario: str,
                  estabelecimento_apelido: str = "") -> GestaoPlanejamentoItem:
    item = db.execute(select(GestaoPlanejamentoItem).where(
        GestaoPlanejamentoItem.planejamento_id == pl.id, GestaoPlanejamentoItem.modelo_id == modelo.id,
        GestaoPlanejamentoItem.empresa == empresa_chave, GestaoPlanejamentoItem.competencia_referencia == comp_ref,
        GestaoPlanejamentoItem.estabelecimento_apelido == estabelecimento_apelido,
    )).scalars().first()
    if item is not None and item.ajuste_manual:
        return item  # exceção pontual aprovada para esta ocorrência: a regeneração não a sobrescreve
    if item is None:
        item = GestaoPlanejamentoItem(planejamento_id=pl.id, modelo_id=modelo.id, empresa=empresa_chave,
                                       competencia_referencia=comp_ref, estabelecimento_apelido=estabelecimento_apelido)
        db.add(item)
    r = calc.resultado
    item.empresa_nome = empresa_nome
    item.prazo_legal_nominal = r.prazo_legal_nominal.isoformat() if r.prazo_legal_nominal else ""
    item.prazo_legal_efetivo = r.prazo_legal_efetivo.isoformat() if r.prazo_legal_efetivo else ""
    item.prazo_interno_nominal = r.prazo_interno_nominal.isoformat()
    item.prazo_interno_efetivo = r.prazo_interno_efetivo.isoformat()
    item.origem_regra_json = json.dumps({"interna": calc.origem_interna, "legal": calc.origem_legal})
    item.responsavel, item.revisor = calc.responsavel, calc.revisor
    item.conflito = bool(calc.conflitos)
    item.conflito_detalhe = "; ".join(f"{c.campo}: {c.perfilANome} × {c.perfilBNome}" for c in calc.conflitos)
    item.alterado_por = usuario
    return item


def _candidatos(db: Session, competencia: str, empresa_filtro: str | None = None,
                 modelo_ids_filtro: list[int] | None = None):
    """Gera `(modelo, empresa, comp_ref, calc, estabelecimento_apelido)` para cada combinação aplicável na
    competência — mesmo cálculo reaproveitado por `gerar_previa` e por `gerar_ocorrencias_complementares`.
    Quando o modelo é `por_estabelecimento`, gera um candidato por `GestaoEmpresaEstabelecimento` cadastrado da
    empresa (nenhum cadastrado = nenhum candidato para o par modelo×empresa)."""
    modelos = {m.id: m for m in db.execute(select(GestaoAtivModelo).where(GestaoAtivModelo.ativo.is_(True))).scalars()}
    # Todas as empresas ativas (grupo Focco + avulsas) — se o Focco não responder agora, `emp_svc.listar` ainda
    # devolve o cadastro local (Focco já visto antes + avulsas), em vez de travar a geração inteira.
    empresas = [e for e in emp_svc.listar(db) if e.ativo]
    if empresa_filtro:
        empresas = [e for e in empresas if e.chave == empresa_filtro]

    for empresa in empresas:
        for mid in cat.atividades_aplicaveis_da_empresa(db, empresa.chave, f"{competencia}-01"):
            if modelo_ids_filtro is not None and mid not in modelo_ids_filtro:
                continue
            modelo = modelos.get(mid)
            if modelo is None:
                continue
            comp_ref = _competencia_candidata(modelo, competencia)
            if comp_ref is None:
                continue
            try:
                calc = cat.calcular_ocorrencia(db, modelo, empresa.chave, comp_ref)
            except RegraGestao:
                continue
            if calc.resultado.prazo_interno_efetivo.strftime("%Y-%m") != competencia:
                continue  # deslocamento sobrescrito diverge do usado para achar a candidata — fica de fora
            if modelo.por_estabelecimento:
                for est in emp_svc.listar_estabelecimentos(db, empresa.chave):
                    yield modelo, empresa, comp_ref, calc, est.apelido
            else:
                yield modelo, empresa, comp_ref, calc, ""


def gerar_previa(db: Session, competencia: str, usuario: str) -> PlanejamentoMensal:
    """Idempotente: reexecutar atualiza os itens existentes (upsert pela chave única) e remove os que
    deixaram de se aplicar (sem perder itens com `ajuste_manual`)."""
    pl = db.execute(select(GestaoPlanejamento).where(GestaoPlanejamento.competencia == competencia)).scalars().first()
    if pl is None:
        pl = GestaoPlanejamento(competencia=competencia, situacao="em_elaboracao")
        db.add(pl)
        db.flush()
    elif pl.situacao not in ("em_elaboracao", "em_ajuste"):
        raise RegraGestao("Este planejamento já foi submetido, aprovado ou liberado: use versão complementar para alterações.")

    vistos: set[tuple[int, str, str, str]] = set()
    for modelo, empresa, comp_ref, calc, estab in _candidatos(db, competencia):
        vistos.add((modelo.id, empresa.chave, comp_ref, estab))
        _upsert_item(db, pl, modelo, empresa.chave, empresa.nome, comp_ref, calc, usuario, estab)

    db.flush()
    antigos = db.execute(select(GestaoPlanejamentoItem).where(GestaoPlanejamentoItem.planejamento_id == pl.id)).scalars().all()
    for item in antigos:
        if not item.ajuste_manual and (item.modelo_id, item.empresa, item.competencia_referencia, item.estabelecimento_apelido) not in vistos:
            db.delete(item)

    pl.gerado_em, pl.gerado_por = datetime.now(timezone.utc), usuario
    db.commit()
    return _planejamento_out(db, pl)


def ajustar_item(db: Session, competencia: str, item_id: int, prazo_interno: str | None, prazo_legal: str | None,
                  responsavel: str | None, revisor: str | None, usuario: str) -> PlanejamentoItem:
    pl = _obter(db, competencia)
    if pl.situacao not in ("em_elaboracao", "em_ajuste"):
        raise RegraGestao("Só é possível ajustar itens de um planejamento em elaboração ou em ajuste.")
    item = db.get(GestaoPlanejamentoItem, item_id)
    if item is None or item.planejamento_id != pl.id:
        raise NaoEncontrado("Item do planejamento não encontrado.")
    if prazo_interno is not None:
        item.prazo_interno_efetivo = prazo_interno
    if prazo_legal is not None:
        item.prazo_legal_efetivo = prazo_legal
    if responsavel is not None:
        item.responsavel = gs.responsavel_ativo(db, responsavel) if responsavel else ""
    if revisor is not None:
        item.revisor = gs.responsavel_ativo(db, revisor) if revisor else ""
    item.ajuste_manual, item.alterado_por = True, usuario
    db.commit()
    nomes = {m.id: m.nome for m in db.execute(select(GestaoAtivModelo)).scalars()}
    return PlanejamentoItem(
        id=item.id, modeloId=item.modelo_id, modeloNome=nomes.get(item.modelo_id, ""), empresa=item.empresa,
        empresaNome=item.empresa_nome, competenciaReferencia=item.competencia_referencia,
        estabelecimentoApelido=item.estabelecimento_apelido, prazoLegalNominal=item.prazo_legal_nominal,
        prazoLegalEfetivo=item.prazo_legal_efetivo, prazoInternoNominal=item.prazo_interno_nominal,
        prazoInternoEfetivo=item.prazo_interno_efetivo, responsavel=item.responsavel, revisor=item.revisor,
        conflito=item.conflito, conflitoDetalhe=item.conflito_detalhe, ajusteManual=item.ajuste_manual,
    )


def _registrar_versao(db: Session, pl: GestaoPlanejamento, situacao_resultante: str, motivo: str, usuario: str) -> None:
    """Cada transição de estado (submissão/aprovação/devolução/liberação/versão complementar) grava uma nova
    versão sequencial — o histórico completo de transições, não só das mudanças materiais de escopo."""
    itens = db.execute(select(GestaoPlanejamentoItem).where(GestaoPlanejamentoItem.planejamento_id == pl.id)).scalars().all()
    snapshot = [{"itemId": i.id, "modeloId": i.modelo_id, "empresa": i.empresa, "competenciaReferencia": i.competencia_referencia,
                 "prazoInternoEfetivo": i.prazo_interno_efetivo, "prazoLegalEfetivo": i.prazo_legal_efetivo,
                 "responsavel": i.responsavel, "revisor": i.revisor} for i in itens]
    pl.versao_atual = (pl.versao_atual or 0) + 1
    db.add(GestaoPlanejamentoVersao(planejamento_id=pl.id, versao=pl.versao_atual, situacao_resultante=situacao_resultante,
                                     motivo=motivo, snapshot_json=json.dumps(snapshot), criado_por=usuario))


def _validacoes_bloqueantes(db: Session, pl: GestaoPlanejamento) -> list[str]:
    nomes = {m.id: m.nome for m in db.execute(select(GestaoAtivModelo)).scalars()}
    itens = db.execute(select(GestaoPlanejamentoItem).where(GestaoPlanejamentoItem.planejamento_id == pl.id)).scalars().all()
    if not itens:
        return ["A prévia não tem nenhum item — gere a prévia antes de submeter."]
    problemas = []
    for i in itens:
        alvo = f"{nomes.get(i.modelo_id, i.modelo_id)} · empresa {i.empresa}"
        if i.conflito:
            problemas.append(f"Conflito de regra não resolvido: {alvo}.")
        if not i.prazo_interno_efetivo:
            problemas.append(f"Prazo interno ausente: {alvo}.")
        if not i.responsavel:
            problemas.append(f"Sem responsável: {alvo}.")
    return problemas


def submeter(db: Session, competencia: str, usuario: str) -> PlanejamentoMensal:
    pl = _obter(db, competencia)
    if pl.situacao not in ("em_elaboracao", "em_ajuste"):
        raise RegraGestao("Só é possível submeter um planejamento em elaboração ou em ajuste.")
    pl.situacao = "aguardando_aprovacao"
    pl.submetido_em, pl.submetido_por = datetime.now(timezone.utc), usuario
    _registrar_versao(db, pl, pl.situacao, "", usuario)
    db.commit()
    return _planejamento_out(db, pl)


def aprovar(db: Session, competencia: str, observacao: str, usuario: str) -> PlanejamentoMensal:
    pl = _obter(db, competencia)
    if pl.situacao != "aguardando_aprovacao":
        raise RegraGestao("Só é possível aprovar um planejamento aguardando aprovação.")
    problemas = _validacoes_bloqueantes(db, pl)
    if problemas:
        raise RegraGestao("Pendências bloqueiam a aprovação — " + " | ".join(problemas[:5]))
    pl.situacao = "aprovado"
    pl.aprovado_em, pl.aprovado_por, pl.observacao = datetime.now(timezone.utc), usuario, observacao
    _registrar_versao(db, pl, pl.situacao, observacao, usuario)
    db.commit()
    return _planejamento_out(db, pl)


def devolver(db: Session, competencia: str, motivo: str, usuario: str) -> PlanejamentoMensal:
    pl = _obter(db, competencia)
    if pl.situacao != "aguardando_aprovacao":
        raise RegraGestao("Só é possível devolver um planejamento aguardando aprovação.")
    pl.situacao = "em_ajuste"
    _registrar_versao(db, pl, pl.situacao, motivo, usuario)
    db.commit()
    return _planejamento_out(db, pl)


def _pendencias_vinculo_legado(db: Session, itens: list[GestaoPlanejamentoItem],
                                modelos: dict[int, GestaoAtivModelo]) -> tuple[list[str], dict[int, Any]]:
    """Atividade marcada para vínculo com o legado precisa de mapeamento cadastrado para a empresa — sem isso
    a ocorrência ficaria "presa" (nunca sincronizada). Reaproveitado por `liberar` e por
    `gerar_ocorrencias_complementares` (mesma checagem, só os itens candidatos mudam)."""
    from app.services import gestao_sync_service as gsync

    pendencias, mapeamento_por_item = [], {}
    for item in itens:
        modelo = modelos.get(item.modelo_id)
        if modelo and modelo.vinculo_modulo_legado:
            mp = gsync.obter_mapeamento(db, item.empresa, item.modelo_id)
            if mp is None:
                pendencias.append(f"«{modelo.nome}» (empresa {item.empresa}): sem mapeamento com o legado «{modelo.vinculo_modulo_legado}».")
            else:
                mapeamento_por_item[item.id] = mp
    return pendencias, mapeamento_por_item


def _prefeituras_para_checklist(db: Session, empresa: str) -> list[GestaoPrefeitura]:
    """Prefeituras ativas do cadastro global, restritas à seleção da empresa quando ela tiver uma configurada
    (Utilitários › Perfis de empresa) — sem seleção, usa o cadastro inteiro (padrão anterior a essa seleção
    existir, continua valendo pra quem nunca configurou)."""
    ids_empresa = {r.prefeitura_id for r in db.execute(
        select(GestaoEmpresaPrefeitura).where(GestaoEmpresaPrefeitura.empresa == empresa)).scalars()}
    q = select(GestaoPrefeitura).where(GestaoPrefeitura.ativa.is_(True))
    if ids_empresa:
        q = q.where(GestaoPrefeitura.id.in_(ids_empresa))
    return db.execute(q.order_by(GestaoPrefeitura.nome)).scalars().all()


def _criar_ocorrencia_de_item(db: Session, item: GestaoPlanejamentoItem, modelo: GestaoAtivModelo | None,
                               usuario: str, mapeamento_por_item: dict[int, Any]) -> GestaoOcorrencia:
    from app.services import gestao_sync_service as gsync

    revisao_status = "pendente" if (modelo and modelo.revisao_obrigatoria) else ""
    ocorrencia = GestaoOcorrencia(
        planejamento_item_id=item.id, modelo_id=item.modelo_id, empresa=item.empresa, empresa_nome=item.empresa_nome,
        competencia_referencia=item.competencia_referencia, estabelecimento_apelido=item.estabelecimento_apelido,
        prazo_legal_efetivo=item.prazo_legal_efetivo, prazo_interno_efetivo=item.prazo_interno_efetivo,
        responsavel=item.responsavel, revisor=item.revisor, revisao_status=revisao_status, alterado_por=usuario,
    )
    db.add(ocorrencia)
    db.flush()
    # Checklist instanciado do template do modelo — editar o catálogo depois não afeta esta ocorrência.
    if modelo is not None and modelo.checklist_prefeituras:
        prefeituras = _prefeituras_para_checklist(db, item.empresa)
        for i, p in enumerate(prefeituras):
            db.add(GestaoOcorrenciaChecklist(ocorrencia_id=ocorrencia.id, modelo_item_id=None, ordem=i,
                                             texto=f"{p.nome} ({p.uf})" if p.uf else p.nome, obrigatorio=False))
    else:
        itens_checklist = db.execute(select(GestaoAtivChecklistItem).where(GestaoAtivChecklistItem.modelo_id == item.modelo_id)
                                     .order_by(GestaoAtivChecklistItem.ordem)).scalars().all()
        for ci in itens_checklist:
            db.add(GestaoOcorrenciaChecklist(ocorrencia_id=ocorrencia.id, modelo_item_id=ci.id, ordem=ci.ordem,
                                             texto=ci.texto, obrigatorio=ci.obrigatorio))
    mp = mapeamento_por_item.get(item.id)
    if mp is not None:
        gsync.criar_vinculo(db, ocorrencia.id, mp.modulo_legado, mp.registro_legado_id, item.competencia_referencia)
    return ocorrencia


def liberar(db: Session, competencia: str, usuario: str) -> PlanejamentoMensal:
    pl = _obter(db, competencia)
    if pl.situacao != "aprovado":
        raise RegraGestao("Só é possível liberar um planejamento aprovado.")
    itens = db.execute(select(GestaoPlanejamentoItem).where(GestaoPlanejamentoItem.planejamento_id == pl.id)).scalars().all()
    modelos = {m.id: m for m in db.execute(select(GestaoAtivModelo)).scalars()}

    pendencias, mapeamento_por_item = _pendencias_vinculo_legado(db, itens, modelos)
    if pendencias:
        raise RegraGestao("Pendências de vínculo com o legado — " + " | ".join(pendencias[:5]))

    for item in itens:
        ja_existe = db.execute(select(GestaoOcorrencia).where(GestaoOcorrencia.planejamento_item_id == item.id)).scalars().first()
        if ja_existe is not None:
            continue
        _criar_ocorrencia_de_item(db, item, modelos.get(item.modelo_id), usuario, mapeamento_por_item)
    pl.situacao = "liberado"
    pl.liberado_em, pl.liberado_por = datetime.now(timezone.utc), usuario
    _registrar_versao(db, pl, pl.situacao, "", usuario)
    db.commit()
    return _planejamento_out(db, pl)


def gerar_ocorrencias_complementares(db: Session, competencia: str, usuario: str, empresa: str | None = None,
                                      modelo_ids: list[int] | None = None) -> PlanejamentoMensal:
    """Cria o que falta para a competência e atualiza com segurança o que já existe: uma ocorrência "pendente"
    é só atualizada no lugar (prazo/responsável recalculados, mesmo id, evidências e checklist preservados);
    qualquer outra situação (em andamento, concluída, não aplicável, cancelada, pendente de liberação) ou item
    com exceção pontual aprovada (`ajuste_manual`) nunca é tocada. Serve para destravar uma combinação modelo×empresa
    vinculada (ou uma mudança de catálogo) depois que o mês já saiu de elaboração/ajuste (`gerar_previa` fica
    bloqueada nesse caso); já estando `liberado`, cria a ocorrência na hora, com a mesma checagem de vínculo
    com o legado que `liberar` já faz. Mesma limpeza de `gerar_previa` para o que deixou de se aplicar (modelo
    desativado, exceção retirada, vigência encerrada...), restrita ao recorte desta chamada (`empresa`/
    `modelo_ids`) e só quando seguro (sem ocorrência, ou ocorrência ainda "pendente")."""
    pl = db.execute(select(GestaoPlanejamento).where(GestaoPlanejamento.competencia == competencia)).scalars().first()
    if pl is None:
        pl = GestaoPlanejamento(competencia=competencia, situacao="em_elaboracao")
        db.add(pl)
        db.flush()

    vistos: set[tuple[int, str, str, str]] = set()
    recem_criados: list[GestaoPlanejamentoItem] = []
    for modelo, emp, comp_ref, calc, estab in _candidatos(db, competencia, empresa, modelo_ids):
        vistos.add((modelo.id, emp.chave, comp_ref, estab))
        item = db.execute(select(GestaoPlanejamentoItem).where(
            GestaoPlanejamentoItem.planejamento_id == pl.id, GestaoPlanejamentoItem.modelo_id == modelo.id,
            GestaoPlanejamentoItem.empresa == emp.chave, GestaoPlanejamentoItem.competencia_referencia == comp_ref,
            GestaoPlanejamentoItem.estabelecimento_apelido == estab,
        )).scalars().first()
        if item is not None and item.ajuste_manual:
            continue  # exceção pontual aprovada para esta ocorrência — nunca mexe, em nenhuma situação

        ocorrencia = None
        if item is not None:
            ocorrencia = db.execute(select(GestaoOcorrencia).where(GestaoOcorrencia.planejamento_item_id == item.id)).scalars().first()
        if ocorrencia is not None and ocorrencia.situacao != "pendente":
            continue  # em andamento, concluída, não aplicável, cancelada, pendente de liberação — nunca mexe

        item = _upsert_item(db, pl, modelo, emp.chave, emp.nome, comp_ref, calc, usuario, estab)
        db.flush()
        if ocorrencia is not None:
            # "pendente": atualiza a ocorrência existente no lugar (mesmo id, evidências/checklist preservados).
            r = calc.resultado
            ocorrencia.prazo_legal_efetivo = r.prazo_legal_efetivo.isoformat() if r.prazo_legal_efetivo else ""
            ocorrencia.prazo_interno_efetivo = r.prazo_interno_efetivo.isoformat()
            ocorrencia.responsavel, ocorrencia.revisor = calc.responsavel or "", calc.revisor or ""
            ocorrencia.alterado_por = usuario
        elif pl.situacao == "liberado":
            recem_criados.append(item)

    antigos_q = select(GestaoPlanejamentoItem).where(GestaoPlanejamentoItem.planejamento_id == pl.id)
    if empresa:
        antigos_q = antigos_q.where(GestaoPlanejamentoItem.empresa == empresa)
    if modelo_ids is not None:
        antigos_q = antigos_q.where(GestaoPlanejamentoItem.modelo_id.in_(modelo_ids))
    for item in db.execute(antigos_q).scalars().all():
        chave = (item.modelo_id, item.empresa, item.competencia_referencia, item.estabelecimento_apelido)
        if item.ajuste_manual or chave in vistos:
            continue
        ocorrencia = db.execute(select(GestaoOcorrencia).where(
            GestaoOcorrencia.planejamento_item_id == item.id)).scalars().first()
        if ocorrencia is not None and ocorrencia.situacao != "pendente":
            continue  # trabalho real registrado — nunca mexe, mesmo tendo deixado de se aplicar
        if ocorrencia is not None:
            db.delete(ocorrencia)
        db.delete(item)
    db.flush()

    if recem_criados:
        modelos = {m.id: m for m in db.execute(select(GestaoAtivModelo)).scalars()}
        pendencias, mapeamento_por_item = _pendencias_vinculo_legado(db, recem_criados, modelos)
        if pendencias:
            raise RegraGestao("Pendências de vínculo com o legado — " + " | ".join(pendencias[:5]))
        for item in recem_criados:
            _criar_ocorrencia_de_item(db, item, modelos.get(item.modelo_id), usuario, mapeamento_por_item)

    db.commit()
    return _planejamento_out(db, pl)


def criar_versao_complementar(db: Session, competencia: str, motivo: str, usuario: str) -> PlanejamentoMensal:
    """Mudança material pós-aprovação/liberação: registra nova versão com snapshot, sem desfazer a liberação —
    itens liberados (já com ocorrência) continuam valendo; o registro serve de histórico auditável da mudança."""
    pl = _obter(db, competencia)
    if pl.situacao not in ("aprovado", "liberado"):
        raise RegraGestao("Versão complementar só se aplica a um planejamento aprovado ou liberado.")
    _registrar_versao(db, pl, pl.situacao, motivo, usuario)
    db.commit()
    return _planejamento_out(db, pl)


def excluir_planejamento(db: Session, competencia: str) -> PlanejamentoExclusaoResultado:
    """Apaga a competência inteira (itens da prévia e ocorrências liberadas, de todas as empresas) — bloqueia
    se qualquer ocorrência já tiver saído de "pendente" (mesma régua de `gerar_ocorrencias_complementares`:
    trabalho real registrado nunca é perdido). Sem bloqueio, a competência fica livre pra `gerar` do zero."""
    pl = _obter(db, competencia)
    itens = db.execute(select(GestaoPlanejamentoItem).where(GestaoPlanejamentoItem.planejamento_id == pl.id)).scalars().all()
    item_ids = [i.id for i in itens]
    ocorrencias = db.execute(select(GestaoOcorrencia).where(
        GestaoOcorrencia.planejamento_item_id.in_(item_ids))).scalars().all() if item_ids else []

    com_trabalho = [o for o in ocorrencias if o.situacao != "pendente"]
    if com_trabalho:
        raise RegraGestao(f"{len(com_trabalho)} ocorrência(s) com trabalho registrado nesta competência — "
                           "não é possível apagar.")

    for o in ocorrencias:
        db.delete(o)
    for v in db.execute(select(GestaoPlanejamentoVersao).where(GestaoPlanejamentoVersao.planejamento_id == pl.id)).scalars():
        db.delete(v)
    for i in itens:
        db.delete(i)
    db.delete(pl)
    db.commit()
    return PlanejamentoExclusaoResultado(ocorrenciasRemovidas=len(ocorrencias), itensRemovidos=len(itens))


def listar_prefeituras_empresa(db: Session, empresa: str) -> list[int]:
    return [r.prefeitura_id for r in db.execute(
        select(GestaoEmpresaPrefeitura).where(GestaoEmpresaPrefeitura.empresa == empresa)).scalars()]


def gravar_e_gerar_prefeituras_empresa(db: Session, empresa: str, prefeitura_ids: list[int],
                                        competencia: str) -> EmpresaPrefeiturasResultado:
    """Substitui a seleção de prefeituras da empresa (Utilitários › Perfis de empresa) e recria o checklist de
    prefeituras nas ocorrências ainda pendentes (sem trabalho real registrado) da competência informada, de
    qualquer atividade `checklistPrefeituras` vinculada a ela — em andamento, concluída etc. nunca é tocada
    (mesma régua do resto do sistema), nem ocorrências de outras competências. Ocorrências novas (próxima
    liberação/gerar-complementar, de qualquer mês) já nascem com esta seleção."""
    atuais = {r.prefeitura_id: r for r in db.execute(
        select(GestaoEmpresaPrefeitura).where(GestaoEmpresaPrefeitura.empresa == empresa)).scalars()}
    desejado = set(prefeitura_ids)
    for pid, r in atuais.items():
        if pid not in desejado:
            db.delete(r)
    for pid in desejado - set(atuais):
        db.add(GestaoEmpresaPrefeitura(empresa=empresa, prefeitura_id=pid))
    db.flush()

    prefeituras = _prefeituras_para_checklist(db, empresa)
    modelos_com_checklist = {m.id for m in db.execute(
        select(GestaoAtivModelo).where(GestaoAtivModelo.checklist_prefeituras.is_(True))).scalars()}
    ocorrencias = db.execute(select(GestaoOcorrencia).where(
        GestaoOcorrencia.empresa == empresa, GestaoOcorrencia.situacao == "pendente",
        GestaoOcorrencia.competencia_referencia == competencia, GestaoOcorrencia.modelo_id.in_(modelos_com_checklist),
    )).scalars().all() if modelos_com_checklist else []

    for oc in ocorrencias:
        for item in db.execute(select(GestaoOcorrenciaChecklist).where(
                GestaoOcorrenciaChecklist.ocorrencia_id == oc.id)).scalars().all():
            db.delete(item)
        db.flush()
        for i, p in enumerate(prefeituras):
            db.add(GestaoOcorrenciaChecklist(ocorrencia_id=oc.id, modelo_item_id=None, ordem=i,
                                             texto=f"{p.nome} ({p.uf})" if p.uf else p.nome, obrigatorio=False))

    db.commit()
    return EmpresaPrefeiturasResultado(prefeituraIds=sorted(desejado), ocorrenciasAtualizadas=len(ocorrencias))
