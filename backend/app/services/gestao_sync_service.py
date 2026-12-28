"""Planejamento de Atividades › Integração com o legado (Fase 3).

**Vínculo estritamente unidirecional: legado → novo.** Este módulo só LÊ os services legados (nunca escreve
neles) e só é IMPORTADO por eles, nunca o inverso — quebrar essa regra reabriria o ciclo de sincronização que
o desenho evita deliberadamente. O mapeamento (empresa+atividade → registro legado) é cadastrado manualmente,
nunca por descrição; o vínculo (1 por ocorrência) nasce na liberação do planejamento
(`gestao_planejamento_service.liberar`) a partir desse mapeamento.

Dois gatilhos de sincronização:
1. **Hook síncrono** — chamado pelos próprios services legados logo após o commit deles
   (`gestao_service.concluir/desfazer/acompanhar_processo/acompanhar_intimacao`,
   `gestao_balancete_service.marcar`), dentro de um `try/except` que só loga: a ação no legado tem que
   funcionar mesmo que a sincronização falhe.
2. **Reconciliação pull idempotente** — relê o estado atual do legado e reaplica a mesma atualização; por ser
   determinística (estado do legado → situação da ocorrência, não um delta), rodar várias vezes converge,
   nunca duplica.

Na tela de execução (Fase 4), uma ocorrência vinculada **não pode ser concluída diretamente** — o front
desabilita a ação e aponta para a tela legada — eliminando qualquer ambiguidade de "onde eu marco isso como
feito" e qualquer risco de escrita concorrente.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gestao import GestaoAtividade, GestaoBalSituacao, GestaoCertificado, GestaoConclusao, GestaoIntimacao, GestaoProcesso
from app.models.gestao_planejamento import GestaoAtivModelo, GestaoMapeamentoLegado, GestaoOcorrencia, GestaoVinculoLegado
from app.schemas_gestao_planejamento import MapeamentoLegado, MapeamentoLegadoIn, VinculoLegado
from app.services.gestao_service import NaoEncontrado, RegraGestao

log = logging.getLogger("app")

_SITUACAO_BALANCETE = {
    "ok": "concluida", "na": "nao_aplicavel", "andamento": "em_andamento", "": "pendente",
    "pendente_terceiros": "aguardando_cliente",
}
_SITUACAO_PROCESSO = {"Concluído": "concluida", "Arquivado": "cancelada", "Aguardando retorno": "aguardando_cliente",
                      "Em andamento": "em_andamento"}
_SITUACAO_INTIMACAO = {"Respondida": "concluida", "Arquivada": "cancelada", "Em atendimento": "em_andamento",
                       "Em análise": "pendente"}
_MODELOS_LEGADO = {"certificado": GestaoCertificado, "atividade_fiscal": GestaoAtividade, "processo_tramita": GestaoProcesso,
                   "intimacao": GestaoIntimacao}


def _chave(modulo: str, registro_id: str, competencia: str = "") -> str:
    return f"{modulo}:{registro_id}:{competencia}"


def _rotulo_registro(db: Session, modulo: str, registro_id: str) -> str:
    if modulo == "balancete":
        return f"Conta {registro_id} (plano de contas)"
    model = _MODELOS_LEGADO.get(modulo)
    if model is None:
        return registro_id
    r = db.get(model, int(registro_id)) if registro_id.isdigit() else None
    if r is None:
        return f"#{registro_id} (não encontrado)"
    if modulo == "certificado":
        return r.nome
    if modulo == "atividade_fiscal":
        return r.descricao
    if modulo == "processo_tramita":
        return f"{r.numero} — {r.assunto}"
    return f"{r.numero} — {r.assunto}"  # intimacao


# ---------------------------------------------------------------- mapeamento (CRUD) ----
def mapeamentos(db: Session, empresa: str) -> list[MapeamentoLegado]:
    nomes = {m.id: m.nome for m in db.execute(select(GestaoAtivModelo)).scalars()}
    q = select(GestaoMapeamentoLegado).where(GestaoMapeamentoLegado.empresa == empresa)
    return [MapeamentoLegado(id=m.id, empresa=m.empresa, empresaNome="", modeloId=m.modelo_id, modeloNome=nomes.get(m.modelo_id, ""),
                            moduloLegado=m.modulo_legado, registroLegadoId=m.registro_legado_id,
                            registroLegadoRotulo=_rotulo_registro(db, m.modulo_legado, m.registro_legado_id))
            for m in db.execute(q).scalars()]


def obter_mapeamento(db: Session, empresa: str, modelo_id: int) -> GestaoMapeamentoLegado | None:
    return db.execute(select(GestaoMapeamentoLegado).where(GestaoMapeamentoLegado.empresa == empresa,
                                                           GestaoMapeamentoLegado.modelo_id == modelo_id)).scalars().first()


def gravar_mapeamento(db: Session, empresa: str, body: MapeamentoLegadoIn, usuario: str) -> list[MapeamentoLegado]:
    modelo = db.get(GestaoAtivModelo, body.modeloId)
    if modelo is None:
        raise NaoEncontrado("Atividade do catálogo não encontrada.")
    if modelo.vinculo_modulo_legado != body.moduloLegado:
        raise RegraGestao(f"Esta atividade está marcada para o módulo legado «{modelo.vinculo_modulo_legado or 'nenhum'}», "
                          f"não «{body.moduloLegado}» — ajuste o catálogo antes.")
    m = obter_mapeamento(db, empresa, body.modeloId)
    if m is None:
        m = GestaoMapeamentoLegado(empresa=empresa, modelo_id=body.modeloId)
        db.add(m)
    m.modulo_legado, m.registro_legado_id, m.alterado_por = body.moduloLegado, body.registroLegadoId, usuario
    db.commit()
    return mapeamentos(db, empresa)


def excluir_mapeamento(db: Session, empresa: str, mid: int) -> list[MapeamentoLegado]:
    m = db.get(GestaoMapeamentoLegado, mid)
    if m is None or m.empresa != empresa:
        raise NaoEncontrado("Mapeamento não encontrado.")
    db.delete(m)
    db.commit()
    return mapeamentos(db, empresa)


# ---------------------------------------------------------------- vínculo (criado na liberação) ----
def criar_vinculo(db: Session, ocorrencia_id: int, modulo: str, registro_id: str, competencia: str) -> None:
    existente = db.execute(select(GestaoVinculoLegado).where(GestaoVinculoLegado.ocorrencia_id == ocorrencia_id)).scalars().first()
    if existente is not None:
        return
    db.add(GestaoVinculoLegado(ocorrencia_id=ocorrencia_id, modulo_legado=modulo, registro_legado_id=registro_id,
                              chave_logica=_chave(modulo, registro_id, competencia)))


def listar_vinculos(db: Session, empresa: str | None = None) -> list[VinculoLegado]:
    nomes = {m.id: m.nome for m in db.execute(select(GestaoAtivModelo)).scalars()}
    q = select(GestaoVinculoLegado)
    saida = []
    for v in db.execute(q).scalars():
        o = db.get(GestaoOcorrencia, v.ocorrencia_id)
        if o is None or (empresa and o.empresa != empresa):
            continue
        saida.append(VinculoLegado(
            id=v.id, ocorrenciaId=v.ocorrencia_id, modeloNome=nomes.get(o.modelo_id, ""), empresa=o.empresa,
            empresaNome=o.empresa_nome, competenciaReferencia=o.competencia_referencia, moduloLegado=v.modulo_legado,
            registroLegadoId=v.registro_legado_id, situacaoOcorrencia=o.situacao, situacaoLegadoSnapshot=v.situacao_legado_snapshot,
            sincronizadoEm=_iso(v.sincronizado_em),
        ))
    return saida


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


# ---------------------------------------------------------------- sincronização ----
def _situacao_ocorrencia(modulo: str, valor_bruto: str) -> str | None:
    if modulo == "balancete":
        return _SITUACAO_BALANCETE.get(valor_bruto)
    if modulo == "atividade_fiscal":
        return "concluida" if valor_bruto == "concluida" else "pendente"
    if modulo == "processo_tramita":
        return _SITUACAO_PROCESSO.get(valor_bruto, "em_andamento")
    if modulo == "intimacao":
        return _SITUACAO_INTIMACAO.get(valor_bruto, "pendente")
    return None


def _refletir(db: Session, vinculo: GestaoVinculoLegado, situacao_bruta: str) -> bool:
    """Devolve True se a situação da ocorrência mudou de fato."""
    nova = _situacao_ocorrencia(vinculo.modulo_legado, situacao_bruta)
    if nova is None:
        return False
    ocorrencia = db.get(GestaoOcorrencia, vinculo.ocorrencia_id)
    if ocorrencia is None:
        return False
    mudou = ocorrencia.situacao != nova
    ocorrencia.situacao = nova
    if nova == "concluida" and ocorrencia.concluida_em is None:
        ocorrencia.concluida_em = datetime.now(timezone.utc)
    elif nova != "concluida":
        ocorrencia.concluida_em, ocorrencia.concluida_por = None, ""
    vinculo.sincronizado_em = datetime.now(timezone.utc)
    vinculo.situacao_legado_snapshot = situacao_bruta
    return mudou


def sincronizar(db: Session, modulo: str, registro_id: str, competencia: str, situacao_bruta: str) -> None:
    """Hook síncrono — nunca propaga exceção (a ação no legado já foi commitada antes desta chamada)."""
    try:
        vinculo = db.execute(select(GestaoVinculoLegado).where(
            GestaoVinculoLegado.modulo_legado == modulo, GestaoVinculoLegado.registro_legado_id == registro_id,
            GestaoVinculoLegado.chave_logica == _chave(modulo, registro_id, competencia))).scalars().first()
        if vinculo is None:
            return
        _refletir(db, vinculo, situacao_bruta)
        db.commit()
    except Exception:
        db.rollback()
        log.exception("Falha ao sincronizar vínculo com o legado (módulo=%s, registro=%s).", modulo, registro_id)


def _situacao_bruta_atual(db: Session, v: GestaoVinculoLegado, empresa: str) -> str | None:
    if v.modulo_legado == "balancete":
        _, conta, competencia = v.chave_logica.split(":", 2)
        sit = db.execute(select(GestaoBalSituacao).where(GestaoBalSituacao.empresa == empresa,
                        GestaoBalSituacao.competencia == competencia, GestaoBalSituacao.conta == conta)).scalars().first()
        return sit.situacao if sit else ""
    if v.modulo_legado == "atividade_fiscal":
        if not v.registro_legado_id.isdigit():
            return None
        _, _, competencia = v.chave_logica.split(":", 2)
        concluida = db.execute(select(GestaoConclusao).where(GestaoConclusao.atividade_id == int(v.registro_legado_id),
                        GestaoConclusao.vencimento.like(f"{competencia}-%"))).scalars().first()
        return "concluida" if concluida else "pendente"
    if v.modulo_legado in ("processo_tramita", "intimacao") and v.registro_legado_id.isdigit():
        model = _MODELOS_LEGADO[v.modulo_legado]
        r = db.get(model, int(v.registro_legado_id))
        return r.situacao if r else None
    return None


def reconciliar(db: Session, empresa: str | None = None) -> tuple[int, int]:
    """Relê o estado atual de cada vínculo e reaplica — idempotente (rodar de novo converge, nunca duplica).
    Devolve (quantos mudaram, total de vínculos considerados)."""
    vinculos = db.execute(select(GestaoVinculoLegado)).scalars().all()
    atualizados = total = 0
    for v in vinculos:
        o = db.get(GestaoOcorrencia, v.ocorrencia_id)
        if o is None or (empresa and o.empresa != empresa):
            continue
        total += 1
        bruta = _situacao_bruta_atual(db, v, o.empresa)
        if bruta is None:
            continue
        if _refletir(db, v, bruta):
            atualizados += 1
    db.commit()
    return atualizados, total
