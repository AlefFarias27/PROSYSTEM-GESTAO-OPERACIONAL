"""Planejamento de Atividades › Indicadores (Fase 5).

Recorte por **mês de execução** (a competência do planejamento mensal onde a ocorrência foi liberada — não a
`competencia_referencia` dela, que pode ser anterior para trimestrais/anuais/deslocadas); `competencia`
(referência) e `empresa` são filtros independentes, opcionais. Tudo calculado sobre `prazo_interno_efetivo` —
o prazo legal é só informativo, nunca entra nas fórmulas (ele nem aparece aqui). Canceladas e não aplicáveis
ficam fora do denominador operacional (seção 15 da especificação). Denominador zero devolve `None`
("não aplicável"), nunca `0%` — `0%` é um resultado real (zero acertos), `None` é a ausência de base de cálculo.

Sem tabela nova: agregação em tempo de leitura sobre `gestao_ocorrencias`, mesmo padrão de
`gestao_balancete_service.resumo()`.
"""
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gestao_planejamento import GestaoAtivModelo, GestaoOcorrencia, GestaoPlanejamento, GestaoPlanejamentoItem
from app.schemas import SessionUser
from app.schemas_gestao_planejamento import Indicadores, IndicadorResponsavel, Reincidencia
from app.services import gestao_service as gs

_FORA_DO_DENOMINADOR = ("cancelada", "nao_aplicavel")
_CONCLUIDOS_PARA_ATRASO = ("concluida", "nao_aplicavel", "cancelada")


def _elegivel(situacao: str) -> bool:
    return situacao not in _FORA_DO_DENOMINADOR


def _atrasada(o: GestaoOcorrencia, hoje: str) -> bool:
    return o.situacao not in _CONCLUIDOS_PARA_ATRASO and bool(o.prazo_interno_efetivo) and o.prazo_interno_efetivo < hoje


def _taxa(numerador: int, denominador: int) -> float | None:
    return round(100 * numerador / denominador, 1) if denominador else None


def indicadores(db: Session, u: SessionUser, mes_execucao: str, competencia: str, empresa: str, escopo: str) -> Indicadores:
    gestor = gs.eh_gestor(db, u)
    eu = gs.login(u)
    q = (select(GestaoOcorrencia)
         .join(GestaoPlanejamentoItem, GestaoOcorrencia.planejamento_item_id == GestaoPlanejamentoItem.id)
         .join(GestaoPlanejamento, GestaoPlanejamentoItem.planejamento_id == GestaoPlanejamento.id)
         .where(GestaoPlanejamento.competencia == mes_execucao))
    if competencia:
        q = q.where(GestaoOcorrencia.competencia_referencia == competencia)
    if empresa:
        q = q.where(GestaoOcorrencia.empresa == empresa)
    todos = gestor and escopo == "todos"
    if not todos:
        q = q.where((GestaoOcorrencia.responsavel == eu) | (GestaoOcorrencia.revisor == eu))

    ocorrencias = db.execute(q).scalars().all()
    hoje = date.today().isoformat()

    total = concluidas = concluidas_no_prazo = concluidas_em_atraso = abertas_vencidas = abertas_no_prazo = 0
    por_resp: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "concluidas": 0, "noPrazo": 0, "emAtraso": 0, "vencidas": 0})
    atraso_por_chave: dict[tuple[str, int], int] = defaultdict(int)
    nomes_empresa: dict[str, str] = {}

    for o in ocorrencias:
        if not _elegivel(o.situacao):
            continue
        total += 1
        resp = por_resp[o.responsavel or "(sem responsável)"]
        resp["total"] += 1
        nomes_empresa.setdefault(o.empresa, o.empresa_nome)

        if o.situacao == "concluida":
            concluidas += 1
            resp["concluidas"] += 1
            no_prazo = bool(o.concluida_em) and o.concluida_em.date().isoformat() <= o.prazo_interno_efetivo
            if no_prazo:
                concluidas_no_prazo += 1
                resp["noPrazo"] += 1
            else:
                concluidas_em_atraso += 1
                resp["emAtraso"] += 1
                atraso_por_chave[(o.empresa, o.modelo_id)] += 1
        else:
            if _atrasada(o, hoje):
                abertas_vencidas += 1
                resp["vencidas"] += 1
                atraso_por_chave[(o.empresa, o.modelo_id)] += 1
            else:
                abertas_no_prazo += 1

    abertas_total = total - concluidas
    nomes_modelo = {m.id: m.nome for m in db.execute(select(GestaoAtivModelo)).scalars()}
    reincidencia = [
        Reincidencia(empresa=emp, empresaNome=nomes_empresa.get(emp, emp), modeloId=mid, modeloNome=nomes_modelo.get(mid, ""),
                    ocorrenciasEmAtraso=qtd)
        for (emp, mid), qtd in sorted(atraso_por_chave.items(), key=lambda x: -x[1]) if qtd >= 2
    ]

    return Indicadores(
        mesExecucao=mes_execucao, competencia=competencia, empresa=empresa, escopo="todos" if todos else "meus",
        totalOcorrencias=total, concluidas=concluidas, concluidasNoPrazo=concluidas_no_prazo, concluidasEmAtraso=concluidas_em_atraso,
        abertasVencidas=abertas_vencidas, abertasNoPrazo=abertas_no_prazo,
        taxaPontualidade=_taxa(concluidas_no_prazo, concluidas), taxaExecucao=_taxa(concluidas, total),
        taxaAtrasoAberto=_taxa(abertas_vencidas, abertas_total),
        porResponsavel=[IndicadorResponsavel(responsavel=r, total=v["total"], concluidas=v["concluidas"],
                                             concluidasNoPrazo=v["noPrazo"], concluidasEmAtraso=v["emAtraso"],
                                             abertasVencidas=v["vencidas"]) for r, v in sorted(por_resp.items())],
        reincidencia=reincidencia[:20],
    )
