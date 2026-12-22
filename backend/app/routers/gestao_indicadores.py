"""Planejamento de Atividades › Indicadores (gate + Central de Acesso).

  GET /api/gestao/indicadores?mesExecucao=AAAA-MM&competencia=&empresa=&escopo=todos|meus
"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao_planejamento import Indicadores
from app.security.gate import usuario_logado
from app.services import gestao_indicadores_service as svc

router = APIRouter(prefix="/api/gestao/indicadores", tags=["gestao-indicadores"])
MesExecucao = Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
CompetenciaOpcional = Annotated[str, Query(pattern=r"^(\d{4}-(0[1-9]|1[0-2]))?$")]
EmpresaOpcional = Annotated[str, Query(pattern=r"^(\d{1,20})?$")]


@router.get("", response_model=ApiResponse[Indicadores])
def obter(mesExecucao: MesExecucao, competencia: CompetenciaOpcional = "", empresa: EmpresaOpcional = "",
         escopo: Literal["todos", "meus"] = Query("todos"), db: Session = Depends(get_db),
         u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.indicadores(db, u, mesExecucao, competencia, empresa, escopo))
