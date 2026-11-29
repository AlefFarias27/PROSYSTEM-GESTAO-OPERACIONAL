"""Rotas de autenticação (protegidas pelo gate).

  GET /api/auth/me  -> dados do usuário da sessão { success, data:{...} }

O frontend consome isto com credentials:'include'; sem sessão o gate já responde 401.
"""
from fastapi import APIRouter, Depends

from app.schemas import ApiResponse, SessionUser
from app.security.gate import usuario_logado

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/me", response_model=ApiResponse[SessionUser])
def me(usuario: SessionUser = Depends(usuario_logado)):
    return ApiResponse(success=True, data=usuario)
