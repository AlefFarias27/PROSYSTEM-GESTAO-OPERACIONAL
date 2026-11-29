"""Schemas Pydantic — contratos de entrada/saída da API.

Padrão de resposta corporativo: { success, data, error }.
"""
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    data: T | None = None
    error: str | None = None


class SessionUser(BaseModel):
    """Usuário da sessão (o que o front consome em /api/auth/me)."""
    id: int
    username: str
    nome: str
    role: str
    portal_id: str | None = None


class PortalUser(BaseModel):
    """Resposta do portal no exchange (HTTP 200): { id, username, nome, role }."""
    id: str
    username: str
    nome: str
    role: str
