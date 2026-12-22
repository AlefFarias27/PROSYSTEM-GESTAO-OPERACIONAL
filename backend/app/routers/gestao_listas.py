"""Cadastro genérico de valores de lista (gate + Central de Acesso) — combobox com busca e criação inline.

  GET/POST       /api/gestao/listas/{categoria}        valores de uma categoria (departamento/orgao/referencia_normativa)
  PUT/DELETE     /api/gestao/listas/{categoria}/{id}    editar ou excluir um valor
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao_listas import CategoriaLista, ValorLista, ValorListaIn
from app.security.gate import usuario_logado
from app.services import gestao_listas_service as svc
from app.services import gestao_service as gs
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao/listas", tags=["gestao-listas"])
Id = Annotated[int, Path(ge=1)]


def _executa(fn, *args):
    try:
        return fn(*args)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/{categoria}", response_model=ApiResponse[list[ValorLista]])
def listar(categoria: CategoriaLista, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar(db, categoria))


@router.post("/{categoria}", response_model=ApiResponse[ValorLista], status_code=201)
def criar(categoria: CategoriaLista, body: ValorListaIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar, db, categoria, None, body, gs.login(u)))


@router.put("/{categoria}/{vid}", response_model=ApiResponse[ValorLista])
def alterar(categoria: CategoriaLista, vid: Id, body: ValorListaIn, db: Session = Depends(get_db),
            u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar, db, categoria, vid, body, gs.login(u)))


@router.delete("/{categoria}/{vid}", response_model=ApiResponse[None])
def excluir(categoria: CategoriaLista, vid: Id, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir, db, categoria, vid)
    return ApiResponse(data=None)
