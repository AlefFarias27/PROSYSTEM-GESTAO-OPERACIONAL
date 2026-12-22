"""Cadastro genérico de valores de lista (combobox com busca e criação inline): departamento/referência
normativa do Catálogo de Atividades, órgão das Intimações fiscais. Um valor nunca usado é excluído de verdade;
um já em uso só pode ser inativado (some das sugestões, os registros que já o usam continuam normalmente)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.gestao import GestaoIntimacao, GestaoValorLista
from app.models.gestao_planejamento import GestaoAtivModelo
from app.schemas_gestao_listas import CategoriaLista, ValorLista, ValorListaIn
from app.services.gestao_service import NaoEncontrado, RegraGestao, _iso

# categoria -> (model, nome da coluna) usados para checar "em uso" na exclusão.
_USO_POR_CATEGORIA = {
    "departamento": (GestaoAtivModelo, "departamento"),
    "referencia_normativa": (GestaoAtivModelo, "referencia_normativa"),
    "orgao": (GestaoIntimacao, "orgao"),
}


def _out(v: GestaoValorLista) -> ValorLista:
    return ValorLista(id=v.id, categoria=v.categoria, valor=v.valor, ativo=v.ativo,
                      alteradoEm=_iso(v.alterado_em), alteradoPor=v.alterado_por)


def listar(db: Session, categoria: CategoriaLista) -> list[ValorLista]:
    q = select(GestaoValorLista).where(GestaoValorLista.categoria == categoria).order_by(GestaoValorLista.valor)
    return [_out(v) for v in db.execute(q).scalars()]


def _obter(db: Session, categoria: CategoriaLista, vid: int) -> GestaoValorLista:
    v = db.get(GestaoValorLista, vid)
    if v is None or v.categoria != categoria:
        raise NaoEncontrado("Valor não encontrado.")
    return v


def gravar(db: Session, categoria: CategoriaLista, vid: int | None, body: ValorListaIn, usuario: str) -> ValorLista:
    igual = db.execute(select(GestaoValorLista).where(
        GestaoValorLista.categoria == categoria, func.lower(GestaoValorLista.valor) == body.valor.lower(),
    )).scalars().first()
    if igual and igual.id != vid:
        v = igual  # mesmo nome já cadastrado (mesmo inativo): reaproveita em vez de duplicar
    elif vid:
        v = _obter(db, categoria, vid)
    else:
        v = GestaoValorLista(categoria=categoria)
        db.add(v)
    v.valor, v.ativo, v.alterado_por = body.valor, body.ativo, usuario
    db.commit()
    return _out(v)


def excluir(db: Session, categoria: CategoriaLista, vid: int) -> None:
    v = _obter(db, categoria, vid)
    model, coluna = _USO_POR_CATEGORIA[categoria]
    em_uso = db.execute(select(func.count()).select_from(model).where(getattr(model, coluna) == v.valor)).scalar()
    if em_uso:
        raise RegraGestao("Este valor já está em uso em algum registro: inative-o em vez de excluir.")
    db.delete(v)
    db.commit()
