"""Planejamento de Atividades › Execução de ocorrências (Fase 4).

Status (seção 12 da especificação): pendente, em_andamento, aguardando_cliente, aguardando_setor, em_revisao,
devolvida, concluida, nao_aplicavel, cancelada. **Atraso não é status** — é condição calculada em toda leitura
(`prazo_interno_efetivo < hoje` e situação ainda aberta), nunca gravada.

Conclusão é bloqueada por três guardas independentes, na ordem em que fazem sentido para quem está executando:
dependência obrigatória não concluída → checklist obrigatório pendente → evidência obrigatória ausente → revisão
obrigatória sem aceite. Dependências entre ocorrências (não entre modelos) são configuração do gestor; marcar
checklist/evidência e mudar status é do responsável (ou do gestor); aceitar/recusar revisão é do revisor
designado (ou do gestor).

**Ocorrência vinculada ao legado (Fase 3) não pode ser concluída por aqui** — a conclusão de verdade acontece
na tela legada (balancete/atividade fiscal/processo/intimação), que sincroniza esta ocorrência via o hook de
`gestao_sync_service`; permitir concluir nos dois lugares reabriria o risco de ciclo que o desenho evita.
"""
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gestao_planejamento import (
    GestaoAtivModelo, GestaoEvidencia, GestaoOcorrencia, GestaoOcorrenciaChecklist, GestaoOcorrenciaDependencia,
    GestaoVinculoLegado,
)
from app.schemas import SessionUser
from app.schemas_gestao_planejamento import ChecklistOcorrenciaItem, Evidencia, Ocorrencia
from app.services import gestao_service as gs
from app.services.gestao_service import NaoEncontrado, RegraGestao

_CONCLUIDOS = ("concluida", "nao_aplicavel", "cancelada")


class SemPermissao(ValueError):
    """Mapeado para 403 no router."""


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _obter(db: Session, oid: int) -> GestaoOcorrencia:
    o = db.get(GestaoOcorrencia, oid)
    if o is None:
        raise NaoEncontrado("Ocorrência não encontrada.")
    return o


def _visivel(db: Session, u: SessionUser, oid: int) -> GestaoOcorrencia:
    """Gestor vê qualquer ocorrência; os demais só a sua (responsável ou revisor) — senão «não encontrada»,
    mesmo padrão do resto do módulo (nunca 403 por existência, só por ação)."""
    o = _obter(db, oid)
    eu = gs.login(u)
    if not gs.eh_gestor(db, u) and o.responsavel != eu and o.revisor != eu:
        raise NaoEncontrado("Ocorrência não encontrada.")
    return o


def _atrasada(o: GestaoOcorrencia) -> bool:
    if o.situacao in _CONCLUIDOS:
        return False
    return bool(o.prazo_interno_efetivo) and o.prazo_interno_efetivo < date.today().isoformat()


def _checklist_out(db: Session, oid: int) -> list[ChecklistOcorrenciaItem]:
    q = select(GestaoOcorrenciaChecklist).where(GestaoOcorrenciaChecklist.ocorrencia_id == oid).order_by(GestaoOcorrenciaChecklist.ordem)
    return [ChecklistOcorrenciaItem(id=i.id, ordem=i.ordem, texto=i.texto, obrigatorio=i.obrigatorio, concluido=i.concluido,
                                    concluidoPor=i.concluido_por, concluidoEm=_iso(i.concluido_em),
                                    iniciadoPor=i.iniciado_por, iniciadoEm=_iso(i.iniciado_em)) for i in db.execute(q).scalars()]


def _evidencias_out(db: Session, oid: int) -> list[Evidencia]:
    q = select(GestaoEvidencia).where(GestaoEvidencia.ocorrencia_id == oid).order_by(GestaoEvidencia.enviado_em)
    return [Evidencia(id=e.id, descricao=e.descricao, referencia=e.referencia, enviadoPor=e.enviado_por,
                      enviadoEm=_iso(e.enviado_em) or "") for e in db.execute(q).scalars()]


def _dependencias_out(db: Session, oid: int) -> list[int]:
    q = select(GestaoOcorrenciaDependencia.predecessora_ocorrencia_id).where(GestaoOcorrenciaDependencia.ocorrencia_id == oid)
    return list(db.execute(q).scalars())


def _vinculo_legado(db: Session, ocorrencia_id: int) -> str:
    v = db.execute(select(GestaoVinculoLegado).where(GestaoVinculoLegado.ocorrencia_id == ocorrencia_id)).scalars().first()
    return v.modulo_legado if v else ""


def _ocorrencia_out(db: Session, o: GestaoOcorrencia) -> Ocorrencia:
    m = db.get(GestaoAtivModelo, o.modelo_id)
    return Ocorrencia(
        id=o.id, modeloId=o.modelo_id, modeloNome=m.nome if m else "", empresa=o.empresa, empresaNome=o.empresa_nome,
        competenciaReferencia=o.competencia_referencia, prazoLegalEfetivo=o.prazo_legal_efetivo, prazoInternoEfetivo=o.prazo_interno_efetivo,
        responsavel=o.responsavel, revisor=o.revisor, situacao=o.situacao, revisaoStatus=o.revisao_status,
        revisaoObrigatoria=m.revisao_obrigatoria if m else False, evidenciaObrigatoria=m.evidencia_obrigatoria if m else False,
        atrasada=_atrasada(o), concluidaEm=_iso(o.concluida_em), concluidaPor=o.concluida_por, observacao=o.observacao,
        checklist=_checklist_out(db, o.id), evidencias=_evidencias_out(db, o.id), dependencias=_dependencias_out(db, o.id),
        alteradoEm=_iso(o.alterado_em), alteradoPor=o.alterado_por, vinculoModuloLegado=_vinculo_legado(db, o.id),
    )


def listar_ocorrencias(db: Session, u: SessionUser, escopo: str) -> list[Ocorrencia]:
    gestor = gs.eh_gestor(db, u)
    eu = gs.login(u)
    q = select(GestaoOcorrencia)
    if not (gestor and escopo == "todos"):
        q = q.where((GestaoOcorrencia.responsavel == eu) | (GestaoOcorrencia.revisor == eu))
    ocorrencias = db.execute(q.order_by(GestaoOcorrencia.prazo_interno_efetivo)).scalars().all()
    return [_ocorrencia_out(db, o) for o in ocorrencias]


def obter_ocorrencia(db: Session, u: SessionUser, oid: int) -> Ocorrencia:
    return _ocorrencia_out(db, _visivel(db, u, oid))


def _pode_executar(db: Session, u: SessionUser, o: GestaoOcorrencia) -> bool:
    return gs.eh_gestor(db, u) or o.responsavel == gs.login(u)


def _bloqueios_para_concluir(db: Session, o: GestaoOcorrencia, m: GestaoAtivModelo | None) -> list[str]:
    bloqueios = []
    deps = db.execute(select(GestaoOcorrenciaDependencia).where(
        GestaoOcorrenciaDependencia.ocorrencia_id == o.id, GestaoOcorrenciaDependencia.obrigatoria.is_(True))).scalars().all()
    for dep in deps:
        predecessora = db.get(GestaoOcorrencia, dep.predecessora_ocorrencia_id)
        if predecessora is not None and predecessora.situacao not in _CONCLUIDOS:
            bloqueios.append(f"Dependência obrigatória ainda não concluída (ocorrência #{predecessora.id}).")
    checklist = db.execute(select(GestaoOcorrenciaChecklist).where(
        GestaoOcorrenciaChecklist.ocorrencia_id == o.id, GestaoOcorrenciaChecklist.obrigatorio.is_(True),
        GestaoOcorrenciaChecklist.concluido.is_(False))).scalars().first()
    if checklist is not None:
        bloqueios.append(f"Item obrigatório do checklist pendente: «{checklist.texto}».")
    if m is not None and m.evidencia_obrigatoria:
        tem_evidencia = db.execute(select(GestaoEvidencia).where(GestaoEvidencia.ocorrencia_id == o.id)).scalars().first()
        if tem_evidencia is None:
            bloqueios.append("Esta atividade exige evidência — nenhuma anexada ainda.")
    if m is not None and m.revisao_obrigatoria and o.revisao_status != "aceita":
        bloqueios.append("Esta atividade exige revisão — ainda não foi aceita pelo revisor.")
    return bloqueios


def transicionar_status(db: Session, u: SessionUser, oid: int, nova_situacao: str, observacao: str) -> Ocorrencia:
    o = _visivel(db, u, oid)
    if not _pode_executar(db, u, o):
        raise SemPermissao("Só o responsável pela ocorrência ou o gestor muda a situação.")
    if _vinculo_legado(db, oid):
        raise RegraGestao("Esta ocorrência é vinculada ao legado — a conclusão é feita na tela original "
                          "(balancete/atividade fiscal/processo/intimação) e reflete aqui automaticamente.")
    m = db.get(GestaoAtivModelo, o.modelo_id)
    if nova_situacao == "concluida":
        bloqueios = _bloqueios_para_concluir(db, o, m)
        if bloqueios:
            raise RegraGestao("Pendências impedem a conclusão — " + " | ".join(bloqueios))
        o.concluida_em, o.concluida_por = datetime.now(timezone.utc), gs.login(u)
    elif o.situacao == "concluida":
        o.concluida_em, o.concluida_por = None, ""  # reabertura: deixa de estar concluída
    o.situacao, o.observacao, o.alterado_por = nova_situacao, observacao or o.observacao, gs.login(u)
    db.commit()
    return _ocorrencia_out(db, o)


def gravar_dependencia(db: Session, u: SessionUser, oid: int, predecessora_id: int, obrigatoria: bool) -> Ocorrencia:
    if not gs.eh_gestor(db, u):
        raise SemPermissao("Só o gestor configura dependências entre ocorrências.")
    o = _obter(db, oid)
    if predecessora_id == oid:
        raise RegraGestao("Uma ocorrência não pode depender de si mesma.")
    if db.get(GestaoOcorrencia, predecessora_id) is None:
        raise NaoEncontrado("Ocorrência predecessora não encontrada.")
    # DFS a partir da candidata a predecessora: se alcançar de volta `oid`, fecha um ciclo.
    grafo: dict[int, list[int]] = {}
    for dep in db.execute(select(GestaoOcorrenciaDependencia)).scalars():
        grafo.setdefault(dep.ocorrencia_id, []).append(dep.predecessora_ocorrencia_id)
    pilha, visitados = [predecessora_id], set()
    while pilha:
        atual = pilha.pop()
        if atual == oid:
            raise RegraGestao("Essa dependência cria um ciclo entre ocorrências.")
        if atual in visitados:
            continue
        visitados.add(atual)
        pilha.extend(grafo.get(atual, []))

    existente = db.execute(select(GestaoOcorrenciaDependencia).where(
        GestaoOcorrenciaDependencia.ocorrencia_id == oid,
        GestaoOcorrenciaDependencia.predecessora_ocorrencia_id == predecessora_id)).scalars().first()
    if existente is None:
        db.add(GestaoOcorrenciaDependencia(ocorrencia_id=oid, predecessora_ocorrencia_id=predecessora_id, obrigatoria=obrigatoria))
    else:
        existente.obrigatoria = obrigatoria
    db.commit()
    return _ocorrencia_out(db, o)


def excluir_dependencia(db: Session, u: SessionUser, oid: int, dep_id: int) -> Ocorrencia:
    if not gs.eh_gestor(db, u):
        raise SemPermissao("Só o gestor configura dependências entre ocorrências.")
    o = _obter(db, oid)
    dep = db.get(GestaoOcorrenciaDependencia, dep_id)
    if dep is None or dep.ocorrencia_id != oid:
        raise NaoEncontrado("Dependência não encontrada.")
    db.delete(dep)
    db.commit()
    return _ocorrencia_out(db, o)


def _obter_item_checklist(db: Session, oid: int, item_id: int) -> GestaoOcorrenciaChecklist:
    item = db.get(GestaoOcorrenciaChecklist, item_id)
    if item is None or item.ocorrencia_id != oid:
        raise NaoEncontrado("Item de checklist não encontrado.")
    return item


def iniciar_checklist_item(db: Session, u: SessionUser, oid: int, item_id: int) -> Ocorrencia:
    """Idempotente: chamar de novo não sobrescreve o primeiro timestamp real de início."""
    o = _visivel(db, u, oid)
    if not _pode_executar(db, u, o):
        raise SemPermissao("Só o responsável pela ocorrência ou o gestor marca o checklist.")
    item = _obter_item_checklist(db, oid, item_id)
    if item.iniciado_em is None:
        item.iniciado_em, item.iniciado_por = datetime.now(timezone.utc), gs.login(u)
        db.commit()
    return _ocorrencia_out(db, o)


def marcar_checklist_item(db: Session, u: SessionUser, oid: int, item_id: int, concluido: bool) -> Ocorrencia:
    o = _visivel(db, u, oid)
    if not _pode_executar(db, u, o):
        raise SemPermissao("Só o responsável pela ocorrência ou o gestor marca o checklist.")
    item = _obter_item_checklist(db, oid, item_id)
    item.concluido = concluido
    item.concluido_por = gs.login(u) if concluido else ""
    item.concluido_em = datetime.now(timezone.utc) if concluido else None
    # Concluir sem ter clicado "iniciar" antes também captura o início (retroativo) — não força um passo extra.
    if concluido and item.iniciado_em is None:
        item.iniciado_em, item.iniciado_por = item.concluido_em, item.concluido_por
    db.commit()
    return _ocorrencia_out(db, o)


def anexar_evidencia(db: Session, u: SessionUser, oid: int, descricao: str, referencia: str) -> Ocorrencia:
    o = _visivel(db, u, oid)
    if not _pode_executar(db, u, o):
        raise SemPermissao("Só o responsável pela ocorrência ou o gestor anexa evidência.")
    db.add(GestaoEvidencia(ocorrencia_id=oid, descricao=descricao, referencia=referencia, enviado_por=gs.login(u)))
    db.commit()
    return _ocorrencia_out(db, o)


def revisar(db: Session, u: SessionUser, oid: int, aceita: bool, observacao: str) -> Ocorrencia:
    o = _visivel(db, u, oid)
    eu = gs.login(u)
    if not (gs.eh_gestor(db, u) or o.revisor == eu):
        raise SemPermissao("Só o revisor designado ou o gestor revisa esta ocorrência.")
    if not o.revisor:
        raise RegraGestao("Esta ocorrência não tem revisor designado.")
    o.revisao_status = "aceita" if aceita else "recusada"
    if observacao:
        o.observacao = observacao
    o.alterado_por = eu
    db.commit()
    return _ocorrencia_out(db, o)
