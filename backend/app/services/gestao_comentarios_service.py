"""Comentários reutilizáveis em qualquer módulo da Gestão Operacional (hoje: fechamento do balancete,
atividades e ocorrências) — ver `GestaoComentario`. Cada chamador identifica o registro comentado por
`modulo` (uma string curta e fixa, ex. "balancete") e `chave` (string que o próprio módulo monta; no
balancete é "empresa|competencia|conta", em atividade/ocorrência é o id). Editar é só de quem escreveu;
excluir é de quem escreveu ou do gestor (ver `gestao_service.eh_gestor`).
"""
from collections import Counter
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gestao import GestaoComentario
from app.schemas import SessionUser
from app.schemas_gestao import Comentario
from app.services import gestao_service as gs
from app.services.gestao_service import NaoEncontrado, RegraGestao


class SemPermissao(PermissionError):
    pass


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() if d else None


def _para_fora(c: GestaoComentario, eu: str) -> Comentario:
    return Comentario(
        id=c.id, autor=c.autor, texto=c.texto, respostaA=c.resposta_a, criadoEm=_iso(c.criado_em) or "",
        editadoEm=_iso(c.editado_em), podeEditar=c.autor == eu, podeExcluir=c.autor == eu,
    )


def listar(db: Session, u: SessionUser, modulo: str, chave: str) -> list[Comentario]:
    eu = gs.login(u)
    gestor = gs.eh_gestor(db, u)
    q = select(GestaoComentario).where(GestaoComentario.modulo == modulo, GestaoComentario.chave == chave).order_by(GestaoComentario.criado_em)
    out = []
    for c in db.execute(q).scalars():
        com = _para_fora(c, eu)
        com.podeExcluir = com.podeEditar or gestor
        out.append(com)
    return out


def contagem(db: Session, modulo: str, chaves: list[str]) -> dict[str, int]:
    if not chaves:
        return {}
    q = select(GestaoComentario.chave).where(GestaoComentario.modulo == modulo, GestaoComentario.chave.in_(chaves))
    return dict(Counter(db.execute(q).scalars()))


def criar(db: Session, u: SessionUser, modulo: str, chave: str, texto: str, resposta_a: int | None) -> Comentario:
    if resposta_a is not None:
        alvo = db.get(GestaoComentario, resposta_a)
        if alvo is None or alvo.modulo != modulo or alvo.chave != chave:
            raise RegraGestao("Comentário de resposta não encontrado neste registro.")
    c = GestaoComentario(modulo=modulo, chave=chave, autor=gs.login(u), texto=texto, resposta_a=resposta_a)
    db.add(c)
    db.commit()
    return _para_fora(c, gs.login(u))


def editar(db: Session, u: SessionUser, comentario_id: int, texto: str) -> Comentario:
    c = db.get(GestaoComentario, comentario_id)
    if c is None:
        raise NaoEncontrado("Comentário não encontrado.")
    eu = gs.login(u)
    if c.autor != eu:
        raise SemPermissao("Só quem escreveu o comentário pode editá-lo.")
    c.texto, c.editado_em = texto, datetime.now(timezone.utc)
    db.commit()
    return _para_fora(c, eu)


def excluir(db: Session, u: SessionUser, comentario_id: int) -> None:
    c = db.get(GestaoComentario, comentario_id)
    if c is None:
        raise NaoEncontrado("Comentário não encontrado.")
    eu = gs.login(u)
    if c.autor != eu and not gs.eh_gestor(db, u):
        raise SemPermissao("Só quem escreveu o comentário ou o gestor pode excluí-lo.")
    db.delete(c)
    db.commit()
