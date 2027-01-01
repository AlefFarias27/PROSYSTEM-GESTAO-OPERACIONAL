"""Gestão Operacional › Setores: hierarquia de pessoas (organograma), com vigência por vínculo e "exceções"
(uma pessoa subordinada a mais de um superior — basta ter mais de um vínculo vigente ao mesmo tempo). A
cascata de visibilidade (quem vê os registros de quem) é resolvida aqui (`subordinados_de`) e consumida por
`gestao_service.meus_e_subordinados`/`visiveis_para` e pelos demais serviços que checam responsável.

Responsável pela empresa é uma pessoa (não um cargo), também com vigência, seguindo o mesmo padrão de
`gestao_bal_responsaveis` (ver `gestao_balancete_service.gravar_responsavel`).

Vigência: nunca edita uma linha já fechada — trocar de superior/cargo/responsável fecha `vigencia_fim` da
antiga e cria uma linha nova. A cascata de visibilidade resolve sempre pela hierarquia vigente HOJE, nunca
pela competência do registro sendo olhado.
"""
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gestao_setor import GestaoEmpresaResponsavel, GestaoSetor, GestaoSetorMembro
from app.schemas_gestao import SetorParaFiltro
from app.schemas_gestao_setor import (
    EmpresaResponsavel, EmpresaResponsavelIn, Setor, SetorIn, SetorMembro, SetorMembroIn,
)
from app.services import gestao_service as gs
from app.services.gestao_service import NaoEncontrado, RegraGestao


def _hoje() -> str:
    return date.today().isoformat()


def _nome_empresa(db: Session, chave: str, atual: str = "") -> str:
    from app.services import gestao_empresas_service as emp_svc
    return next((e.nome for e in emp_svc.listar(db) if e.chave == chave), atual or f"Empresa {chave}")


def _vigentes(rows, hoje: str) -> list:
    return [r for r in rows if r.vigencia_inicio <= hoje and (not r.vigencia_fim or hoje <= r.vigencia_fim)]


def subordinados_de(db: Session, usuario: str, hoje: str | None = None) -> set[str]:
    """Quem está, direta ou indiretamente, subordinado a `usuario` nos vínculos vigentes hoje. Cobre exceções
    (mais de um superior) naturalmente: se alguém tem dois vínculos ativos com superiores diferentes, aparece
    nos subordinados de ambos."""
    hoje = hoje or _hoje()
    membros = _vigentes(list(db.execute(select(GestaoSetorMembro)).scalars()), hoje)
    diretos: dict[str, list[str]] = defaultdict(list)
    for m in membros:
        if m.superior:
            diretos[m.superior].append(m.usuario)
    vistos: set[str] = set()
    fila = [usuario]
    while fila:
        atual = fila.pop()
        for sub in diretos.get(atual, []):
            if sub not in vistos:
                vistos.add(sub)
                fila.append(sub)
    return vistos


# ---------------------------------------------------------------- setores/membros ----
def _membro_out(m: GestaoSetorMembro) -> SetorMembro:
    return SetorMembro(id=m.id, setorId=m.setor_id, usuario=m.usuario, cargo=m.cargo, superior=m.superior,
                       vigenciaInicio=m.vigencia_inicio, vigenciaFim=m.vigencia_fim)


def listar_setores(db: Session) -> list[Setor]:
    setores = list(db.execute(select(GestaoSetor).order_by(GestaoSetor.nome)).scalars())
    membros = list(db.execute(select(GestaoSetorMembro).order_by(GestaoSetorMembro.usuario)).scalars())
    por_setor: dict[int, list[SetorMembro]] = defaultdict(list)
    for m in membros:
        por_setor[m.setor_id].append(_membro_out(m))
    return [Setor(id=s.id, nome=s.nome, ativo=s.ativo, membros=por_setor.get(s.id, [])) for s in setores]


def setores_para_filtro(db: Session, hoje: str | None = None) -> list[SetorParaFiltro]:
    """Para o filtro "Setor" da Visão Geral — só os usernames vigentes hoje em cada setor ativo."""
    hoje = hoje or _hoje()
    setores = list(db.execute(select(GestaoSetor).where(GestaoSetor.ativo).order_by(GestaoSetor.nome)).scalars())
    membros = _vigentes(list(db.execute(select(GestaoSetorMembro)).scalars()), hoje)
    por_setor: dict[int, set[str]] = defaultdict(set)
    for m in membros:
        por_setor[m.setor_id].add(m.usuario)
    return [SetorParaFiltro(id=s.id, nome=s.nome, membros=sorted(por_setor.get(s.id, set()))) for s in setores]


def gravar_setor(db: Session, body: SetorIn, sid: int | None = None) -> Setor:
    s = db.get(GestaoSetor, sid) if sid else None
    if s is None:
        s = GestaoSetor(nome=body.nome, ativo=body.ativo)
        db.add(s)
    else:
        s.nome, s.ativo = body.nome, body.ativo
    db.commit()
    return Setor(id=s.id, nome=s.nome, ativo=s.ativo, membros=[])


def excluir_setor(db: Session, sid: int) -> None:
    s = db.get(GestaoSetor, sid)
    if s is None:
        raise NaoEncontrado("Setor não encontrado.")
    db.delete(s)
    db.commit()


def gravar_membro(db: Session, body: SetorMembroIn) -> SetorMembro:
    if db.get(GestaoSetor, body.setorId) is None:
        raise RegraGestao("Setor não encontrado.")
    usuario = gs.responsavel_ativo(db, body.usuario)
    superior = gs.responsavel_ativo(db, body.superior) if body.superior else ""
    if superior and superior == usuario:
        raise RegraGestao("Uma pessoa não pode ser superior dela mesma.")
    m = GestaoSetorMembro(setor_id=body.setorId, usuario=usuario, cargo=body.cargo, superior=superior,
                         vigencia_inicio=body.vigenciaInicio, vigencia_fim=body.vigenciaFim)
    db.add(m)
    db.commit()
    return _membro_out(m)


def excluir_membro(db: Session, mid: int) -> None:
    m = db.get(GestaoSetorMembro, mid)
    if m is None:
        raise NaoEncontrado("Vínculo não encontrado.")
    db.delete(m)
    db.commit()


# ---------------------------------------------------------------- responsável pela empresa ----
def _resp_empresa_out(r: GestaoEmpresaResponsavel) -> EmpresaResponsavel:
    return EmpresaResponsavel(id=r.id, empresa=r.empresa, responsavel=r.responsavel,
                              vigenciaInicio=r.vigencia_inicio, vigenciaFim=r.vigencia_fim)


def listar_responsaveis_empresa(db: Session, empresa: str) -> list[EmpresaResponsavel]:
    q = select(GestaoEmpresaResponsavel).where(GestaoEmpresaResponsavel.empresa == empresa) \
        .order_by(GestaoEmpresaResponsavel.vigencia_inicio)
    return [_resp_empresa_out(r) for r in db.execute(q).scalars()]


def resolver_responsavel_empresa(db: Session, empresa: str, hoje: str | None = None) -> str:
    hoje = hoje or _hoje()
    q = select(GestaoEmpresaResponsavel).where(GestaoEmpresaResponsavel.empresa == empresa) \
        .order_by(GestaoEmpresaResponsavel.vigencia_inicio)
    atual = ""
    for r in db.execute(q).scalars():
        if r.vigencia_inicio <= hoje:
            atual = r.responsavel
    return atual


def gravar_responsavel_empresa(db: Session, empresa: str, body: EmpresaResponsavelIn, usuario: str) -> list[EmpresaResponsavel]:
    responsavel = gs.responsavel_ativo(db, body.responsavel)
    q = select(GestaoEmpresaResponsavel).where(GestaoEmpresaResponsavel.empresa == empresa,
                                               GestaoEmpresaResponsavel.vigencia_inicio == body.vigenciaInicio)
    r = db.execute(q).scalar_one_or_none()
    if r is None:
        r = GestaoEmpresaResponsavel(empresa=empresa, empresa_nome=_nome_empresa(db, empresa),
                                     vigencia_inicio=body.vigenciaInicio)
        db.add(r)
    r.responsavel, r.vigencia_fim, r.alterado_por = responsavel, body.vigenciaFim, usuario
    db.commit()
    return listar_responsaveis_empresa(db, empresa)


def excluir_responsavel_empresa(db: Session, empresa: str, rid: int) -> list[EmpresaResponsavel]:
    r = db.get(GestaoEmpresaResponsavel, rid)
    if r is None:
        raise NaoEncontrado("Responsável não encontrado.")
    db.delete(r)
    db.commit()
    return listar_responsaveis_empresa(db, empresa)
