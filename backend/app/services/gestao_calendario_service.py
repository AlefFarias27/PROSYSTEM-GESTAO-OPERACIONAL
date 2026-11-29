"""Calendário de dias não úteis da Gestão Operacional — usado no prazo do fechamento do balancete (Nº dia útil
do mês seguinte). Sábados e domingos são automáticos; aqui ficam feriados e dias não úteis adicionais.

A instalação traz o «Calendário Padrão Projeart» 2026–2040 (cópia do Cronograma de Fechamento do ProSystem ·
Contabilidade, nov/2026). Daqui em diante ele é mantido só neste sistema (Utilitários › Gestão Operacional ›
Calendário). Calendário usado por algum prazo do balancete não pode ser excluído.
"""
import re
import unicodedata
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.gestao import GestaoBalPrazo, GestaoCalendario, GestaoCalendarioDia
from app.schemas_gestao import Calendario, CalendarioIn, DiaNaoUtil, DiaNaoUtilIn
from app.services.gestao_service import NaoEncontrado, RegraGestao


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def listar(db: Session) -> list[Calendario]:
    usos = dict(db.execute(select(GestaoBalPrazo.calendario, func.count()).where(GestaoBalPrazo.calendario != "")
                           .group_by(GestaoBalPrazo.calendario)).all())
    dias: dict[str, list[DiaNaoUtil]] = {}
    for d in db.execute(select(GestaoCalendarioDia).order_by(GestaoCalendarioDia.data)).scalars():
        dias.setdefault(d.calendario_id, []).append(DiaNaoUtil(data=d.data, descricao=d.descricao, tipo=d.tipo))
    return [Calendario(id=c.id, nome=c.nome, inicio=c.inicio, fim=c.fim, descricao=c.descricao, dias=dias.get(c.id, []),
                       emUso=usos.get(c.id, 0), alteradoEm=_iso(c.alterado_em), alteradoPor=c.alterado_por)
            for c in db.execute(select(GestaoCalendario).order_by(GestaoCalendario.nome)).scalars()]


def _obter(db: Session, cid: str) -> GestaoCalendario:
    c = db.get(GestaoCalendario, cid)
    if c is None:
        raise NaoEncontrado("Calendário não encontrado.")
    return c


def _slug(db: Session, nome: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFD", nome).encode("ascii", "ignore").decode().lower()).strip("-")[:32]
    base = base or "calendario"
    cid, n = base, 2
    while db.get(GestaoCalendario, cid) is not None:
        cid, n = f"{base}-{n}", n + 1
    return cid


def _validar(db: Session, body: CalendarioIn, cid: str | None) -> None:
    if body.inicio and body.fim and body.fim < body.inicio:
        raise RegraGestao("O fim da vigência não pode ser antes do início.")
    igual = db.execute(select(GestaoCalendario).where(func.lower(GestaoCalendario.nome) == body.nome.lower())).scalars().first()
    if igual and igual.id != cid:
        raise RegraGestao(f"Já existe o calendário «{igual.nome}».")


def criar(db: Session, body: CalendarioIn, usuario: str) -> list[Calendario]:
    _validar(db, body, None)
    origem = _obter(db, body.copiarDe) if body.copiarDe else None
    c = GestaoCalendario(id=_slug(db, body.nome), nome=body.nome, inicio=body.inicio, fim=body.fim, descricao=body.descricao,
                         alterado_por=usuario)
    db.add(c)
    if origem is not None:
        for d in db.execute(select(GestaoCalendarioDia).where(GestaoCalendarioDia.calendario_id == origem.id)).scalars():
            db.add(GestaoCalendarioDia(calendario_id=c.id, data=d.data, descricao=d.descricao, tipo=d.tipo))
    db.commit()
    return listar(db)


def alterar(db: Session, cid: str, body: CalendarioIn, usuario: str) -> list[Calendario]:
    c = _obter(db, cid)
    _validar(db, body, cid)
    c.nome, c.inicio, c.fim, c.descricao, c.alterado_por = body.nome, body.inicio, body.fim, body.descricao, usuario
    c.alterado_em = datetime.now(timezone.utc)
    db.commit()
    return listar(db)


def excluir(db: Session, cid: str) -> list[Calendario]:
    c = _obter(db, cid)
    usos = db.execute(select(func.count()).select_from(GestaoBalPrazo).where(GestaoBalPrazo.calendario == cid)).scalar()
    if usos:
        raise RegraGestao("Este calendário é usado no prazo geral do fechamento do balancete: troque o calendário lá antes.")
    db.delete(c)
    db.commit()
    return listar(db)


def gravar_dia(db: Session, cid: str, body: DiaNaoUtilIn, usuario: str) -> list[Calendario]:
    c = _obter(db, cid)
    d = db.get(GestaoCalendarioDia, (cid, body.data))
    if d is None:
        d = GestaoCalendarioDia(calendario_id=cid, data=body.data)
        db.add(d)
    d.descricao, d.tipo = body.descricao, body.tipo or "Dia não útil"
    c.alterado_por, c.alterado_em = usuario, datetime.now(timezone.utc)
    db.commit()
    return listar(db)


def excluir_dia(db: Session, cid: str, data: str, usuario: str) -> list[Calendario]:
    c = _obter(db, cid)
    d = db.get(GestaoCalendarioDia, (cid, data))
    if d is None:
        raise NaoEncontrado("Dia não encontrado neste calendário.")
    db.delete(d)
    c.alterado_por, c.alterado_em = usuario, datetime.now(timezone.utc)
    db.commit()
    return listar(db)
