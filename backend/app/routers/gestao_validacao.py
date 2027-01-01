"""Motor de comprovação fiscal (Fase 6) › cadastro: tipos de documento (+ campos) e regras de validação por
atividade-modelo, e os cadastros de apoio do MIT (códigos, prazos).

  GET    /api/gestao/atividades-modelo/{mid}/tipos-documento              lista
  PUT    /api/gestao/atividades-modelo/{mid}/tipos-documento/{tid}        grava (tid=0 cria)
  DELETE /api/gestao/atividades-modelo/{mid}/tipos-documento/{tid}        exclui
  GET    /api/gestao/atividades-modelo/{mid}/regras-validacao             lista
  PUT    /api/gestao/atividades-modelo/{mid}/regras-validacao/{rid}       grava (rid=0 cria)
  DELETE /api/gestao/atividades-modelo/{mid}/regras-validacao/{rid}       exclui
  GET/PUT/DELETE /api/gestao/mit/codigos[/{id}]                           cadastro de apoio do MIT
  GET/PUT/DELETE /api/gestao/mit/prazos[/{id}]
  POST /api/gestao/validacao/exemplos/pdf           mapeador visual: estrutura de um PDF de exemplo
  POST /api/gestao/validacao/exemplos/xml           mapeador visual: árvore de um XML de exemplo
  POST /api/gestao/validacao/exemplos/sugerir-campo mapeador visual: sugere rótulo/captura a partir de um clique
  GET  /api/gestao/validacao/exemplos/anexos                 lista anexos reais já enviados desse tipo de documento
  GET  /api/gestao/validacao/exemplos/anexos/{aid}            estrutura de um desses anexos (mesmo formato de /pdf e /xml)
  GET  /api/gestao/validacao/exemplos/anexos/{aid}/arquivo    baixa o arquivo bruto (para pdf.js renderizar/"baixar")
"""
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Path, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ApiResponse, SessionUser
from app.schemas_gestao_validacao import (
    AnexoExemplo, ExemploDeAnexo, ExemploPdf, MitCodigo, MitCodigoIn,
    MitPrazo, MitPrazoIn, NoXml, RegraValidacao, RegraValidacaoIn, SugerirCampoIn, SugestaoCampo, TipoDocumento,
    TipoDocumentoIn,
)
from app.security.gate import usuario_logado
from app.services import gestao_extracao_service as extracao
from app.services import gestao_service as gs
from app.services import gestao_validacao_cadastro_service as svc
from app.services.gestao_extracao_service import ErroExtracao
from app.services.gestao_service import NaoEncontrado, RegraGestao

router = APIRouter(prefix="/api/gestao", tags=["gestao-validacao-cadastro"])
Id = Annotated[int, Path(ge=1)]


def _executa(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except NaoEncontrado as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RegraGestao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/atividades-modelo/{mid}/tipos-documento", response_model=ApiResponse[list[TipoDocumento]])
def listar_tipos_documento(mid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_tipos_documento(db, mid))


@router.put("/atividades-modelo/{mid}/tipos-documento/{tid}", response_model=ApiResponse[TipoDocumento])
def gravar_tipo_documento(body: TipoDocumentoIn, mid: Id, tid: int = Path(ge=0), db: Session = Depends(get_db),
                         u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_tipo_documento, db, mid, tid or None, body, gs.login(u)))


@router.delete("/atividades-modelo/{mid}/tipos-documento/{tid}", response_model=ApiResponse[None])
def excluir_tipo_documento(mid: Id, tid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_tipo_documento, db, mid, tid)
    return ApiResponse(data=None)


@router.get("/atividades-modelo/{mid}/regras-validacao", response_model=ApiResponse[list[RegraValidacao]])
def listar_regras(mid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_regras(db, mid))


@router.put("/atividades-modelo/{mid}/regras-validacao/{rid}", response_model=ApiResponse[RegraValidacao])
def gravar_regra(body: RegraValidacaoIn, mid: Id, rid: int = Path(ge=0), db: Session = Depends(get_db),
                 u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_regra, db, mid, rid or None, body, gs.login(u)))


@router.delete("/atividades-modelo/{mid}/regras-validacao/{rid}", response_model=ApiResponse[None])
def excluir_regra(mid: Id, rid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_regra, db, mid, rid)
    return ApiResponse(data=None)


@router.get("/mit/codigos", response_model=ApiResponse[list[MitCodigo]])
def listar_mit_codigos(db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_mit_codigos(db))


@router.put("/mit/codigos/{cid}", response_model=ApiResponse[MitCodigo])
def gravar_mit_codigo(body: MitCodigoIn, cid: int = Path(ge=0), db: Session = Depends(get_db),
                      u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_mit_codigo, db, cid or None, body, gs.login(u)))


@router.delete("/mit/codigos/{cid}", response_model=ApiResponse[None])
def excluir_mit_codigo(cid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_mit_codigo, db, cid)
    return ApiResponse(data=None)


@router.get("/mit/prazos", response_model=ApiResponse[list[MitPrazo]])
def listar_mit_prazos(db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_mit_prazos(db))


@router.put("/mit/prazos/{pid}", response_model=ApiResponse[MitPrazo])
def gravar_mit_prazo(body: MitPrazoIn, pid: int = Path(ge=0), db: Session = Depends(get_db),
                     u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=_executa(svc.gravar_mit_prazo, db, pid or None, body, gs.login(u)))


@router.delete("/mit/prazos/{pid}", response_model=ApiResponse[None])
def excluir_mit_prazo(pid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    _executa(svc.excluir_mit_prazo, db, pid)
    return ApiResponse(data=None)


# ---------------------------------------------------------------- mapeador visual (documento de exemplo) ----
def _executa_extracao(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ErroExtracao as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/validacao/exemplos/pdf", response_model=ApiResponse[ExemploPdf])
async def mapear_exemplo_pdf(arquivo: UploadFile = File(...), u: SessionUser = Depends(usuario_logado)):
    conteudo = await arquivo.read()
    paginas = _executa_extracao(extracao.palavras_por_pagina, conteudo)
    return ApiResponse(data=ExemploPdf(paginas=paginas))


@router.post("/validacao/exemplos/xml", response_model=ApiResponse[NoXml])
async def mapear_exemplo_xml(arquivo: UploadFile = File(...), u: SessionUser = Depends(usuario_logado)):
    conteudo = await arquivo.read()
    return ApiResponse(data=_executa_extracao(extracao.arvore_xml, conteudo))


@router.post("/validacao/exemplos/sugerir-campo", response_model=ApiResponse[SugestaoCampo])
def sugerir_campo(body: SugerirCampoIn, u: SessionUser = Depends(usuario_logado)):
    palavras = [p.model_dump() for p in body.palavras]
    sugestao = extracao.sugerir_rotulo(palavras, body.indices, body.tipoDado, body.juncaoForcada)
    if not sugestao:
        raise HTTPException(
            status_code=404,
            detail="Não consegui identificar um rótulo perto desse valor — tente clicar em outro ponto ou preencha manualmente.")
    return ApiResponse(data=SugestaoCampo(**sugestao))


@router.get("/validacao/exemplos/anexos", response_model=ApiResponse[list[AnexoExemplo]])
def listar_anexos_exemplo(tipoDocumentoCodigo: str, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    return ApiResponse(data=svc.listar_anexos_exemplo(db, tipoDocumentoCodigo))


@router.get("/validacao/exemplos/anexos/{aid}", response_model=ApiResponse[ExemploDeAnexo])
def mapear_exemplo_anexo(aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    anexo, tipo = _executa(svc.anexo_exemplo, db, aid)
    with open(anexo.caminho, "rb") as arq:
        conteudo = arq.read()
    if tipo.formato == "pdf":
        paginas = _executa_extracao(extracao.palavras_por_pagina, conteudo)
        return ApiResponse(data=ExemploDeAnexo(formato="pdf", pdf=ExemploPdf(paginas=paginas)))
    if tipo.formato == "xml":
        return ApiResponse(data=ExemploDeAnexo(formato="xml", xml=_executa_extracao(extracao.arvore_xml, conteudo)))
    raise HTTPException(status_code=422, detail="Mapeamento visual de documentos JSON ainda não é suportado.")


@router.get("/validacao/exemplos/anexos/{aid}/arquivo")
def baixar_anexo_exemplo(aid: Id, db: Session = Depends(get_db), u: SessionUser = Depends(usuario_logado)):
    anexo, _tipo = _executa(svc.anexo_exemplo, db, aid)
    return FileResponse(anexo.caminho, media_type=anexo.mime_tipo or "application/octet-stream", filename=anexo.nome_original)
