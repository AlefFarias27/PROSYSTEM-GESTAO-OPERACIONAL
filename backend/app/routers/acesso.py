"""Rotas da Central de Acesso (protegidas pelo gate e pela trava de permissão). Contrato: docs/acesso-api.md.

  GET    /api/acesso/me                      permissões da sessão (qualquer usuário logado)
  GET    /api/acesso/telas                   catálogo de telas
  GET    /api/acesso/usuarios                PUT|DELETE /api/acesso/usuarios/{username}
  GET    /api/acesso/perfis                  POST /api/acesso/perfis  PUT|DELETE /api/acesso/perfis/{pid}
"""
from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_acesso import MeuAcesso, Perfil, PerfilIn, Tela, Usuario, UsuarioIn
from app.security.gate import usuario_logado
from app.services import acesso_service as svc

router = APIRouter(prefix="/api/acesso", tags=["acesso"])

LOGIN = r"^[^\s/]{1,255}$"


def _executar(fn, *args):
    try:
        return fn(*args)
    except svc.NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except svc.RegraAcessoError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/me", response_model=ApiResponse[MeuAcesso])
def me(db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.meu_acesso(db, u))


@router.get("/telas", response_model=ApiResponse[list[Tela]])
def telas(_u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.telas())


@router.get("/usuarios", response_model=ApiResponse[list[Usuario]])
def usuarios(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_usuarios(db))


@router.put("/usuarios/{username}", response_model=ApiResponse[list[Usuario]])
def gravar_usuario(body: UsuarioIn, username: str = Path(pattern=LOGIN), db: Session = Depends(get_db),
                   u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executar(svc.gravar_usuario, db, username, body, u.username))


@router.delete("/usuarios/{username}", response_model=ApiResponse[list[Usuario]])
def excluir_usuario(username: str = Path(pattern=LOGIN), db: Session = Depends(get_db),
                    _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executar(svc.excluir_usuario, db, username))


@router.get("/perfis", response_model=ApiResponse[list[Perfil]])
def perfis(db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_perfis(db))


@router.post("/perfis", response_model=ApiResponse[list[Perfil]], status_code=201)
def criar_perfil(body: PerfilIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executar(svc.criar_perfil, db, body, u.username))


@router.put("/perfis/{pid}", response_model=ApiResponse[list[Perfil]])
def alterar_perfil(pid: int, body: PerfilIn, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executar(svc.alterar_perfil, db, pid, body, u.username))


@router.delete("/perfis/{pid}", response_model=ApiResponse[list[Perfil]])
def excluir_perfil(pid: int, db: Session = Depends(get_db), _u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executar(svc.excluir_perfil, db, pid))
