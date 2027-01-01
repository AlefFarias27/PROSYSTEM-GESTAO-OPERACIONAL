"""CRUD do motor de comprovação fiscal (Fase 6) — tipos de documento (+ campos) e regras de validação por
atividade-modelo, e os cadastros de apoio do MIT (códigos, prazos). Mesmo padrão de
`gestao_catalogo_service.py`: `gravar_X(db, id|None, body, usuario)` cria (id None) ou atualiza.
"""
import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gestao_planejamento import GestaoAnexo, GestaoEvidencia, GestaoOcorrencia
from app.models.gestao_validacao import (
    GestaoMitCodigo, GestaoMitPrazo, GestaoRegraValidacao, GestaoTipoDocumento,
    GestaoTipoDocumentoCampo,
)
from app.schemas_gestao_validacao import (
    AnexoExemplo, AreaRelativa, MitCodigo, MitCodigoIn, MitPrazo, MitPrazoIn,
    RegraValidacao, RegraValidacaoIn, TipoDocumento, TipoDocumentoCampo, TipoDocumentoIn,
)
from app.services.gestao_service import NaoEncontrado, RegraGestao


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


# ---------------------------------------------------------------- tipo de documento ----
def _area_de_json(raw: str) -> AreaRelativa | None:
    if not raw:
        return None
    try:
        return AreaRelativa(**json.loads(raw))
    except (ValueError, TypeError):
        return None


def _campo_out(c: GestaoTipoDocumentoCampo) -> TipoDocumentoCampo:
    return TipoDocumentoCampo(id=c.id, campo=c.campo, rotulo=c.rotulo, tipoDado=c.tipo_dado, xpath=c.xpath,
                              repeticaoXpath=c.repeticao_xpath, rotuloAncora=c.rotulo_ancora, captura=c.captura,
                              area=_area_de_json(c.area_relativa_json), pagina=c.pagina, ordem=c.ordem)


def _tipo_documento_out(db: Session, t: GestaoTipoDocumento) -> TipoDocumento:
    campos = db.execute(select(GestaoTipoDocumentoCampo).where(
        GestaoTipoDocumentoCampo.tipo_documento_id == t.id).order_by(GestaoTipoDocumentoCampo.ordem)).scalars().all()
    return TipoDocumento(id=t.id, modeloId=t.modelo_id, codigo=t.codigo, nome=t.nome, formato=t.formato,
                         obrigatorio=t.obrigatorio, ativo=t.ativo, campos=[_campo_out(c) for c in campos],
                         alteradoEm=_iso(t.alterado_em), alteradoPor=t.alterado_por)


def listar_tipos_documento(db: Session, modelo_id: int) -> list[TipoDocumento]:
    tipos = db.execute(select(GestaoTipoDocumento).where(
        GestaoTipoDocumento.modelo_id == modelo_id).order_by(GestaoTipoDocumento.id)).scalars().all()
    return [_tipo_documento_out(db, t) for t in tipos]


def gravar_tipo_documento(db: Session, modelo_id: int, tid: int | None, body: TipoDocumentoIn, usuario: str) -> TipoDocumento:
    if tid is None:
        existente = db.execute(select(GestaoTipoDocumento).where(GestaoTipoDocumento.codigo == body.codigo)).scalars().first()
        if existente is not None:
            raise RegraGestao(f"Já existe um tipo de documento com o código «{body.codigo}».")
        t = GestaoTipoDocumento(modelo_id=modelo_id, codigo=body.codigo)
        db.add(t)
    else:
        t = db.get(GestaoTipoDocumento, tid)
        if t is None or t.modelo_id != modelo_id:
            raise NaoEncontrado("Tipo de documento não encontrado.")
    t.nome, t.formato, t.obrigatorio, t.ativo = body.nome, body.formato, body.obrigatorio, body.ativo
    t.alterado_por = usuario
    db.flush()
    db.execute(GestaoTipoDocumentoCampo.__table__.delete().where(GestaoTipoDocumentoCampo.tipo_documento_id == t.id))
    for i, c in enumerate(body.campos):
        db.add(GestaoTipoDocumentoCampo(
            tipo_documento_id=t.id, campo=c.campo, rotulo=c.rotulo, tipo_dado=c.tipoDado, xpath=c.xpath,
            repeticao_xpath=c.repeticaoXpath, rotulo_ancora=c.rotuloAncora, captura=c.captura,
            area_relativa_json=json.dumps(c.area.model_dump()) if c.area else "", pagina=c.pagina,
            ordem=c.ordem or i))
    db.commit()
    return _tipo_documento_out(db, t)


def excluir_tipo_documento(db: Session, modelo_id: int, tid: int) -> None:
    t = db.get(GestaoTipoDocumento, tid)
    if t is None or t.modelo_id != modelo_id:
        raise NaoEncontrado("Tipo de documento não encontrado.")
    db.delete(t)
    db.commit()


# ---------------------------------------------------------------- regra de validação ----
def _regra_out(r: GestaoRegraValidacao) -> RegraValidacao:
    import json
    return RegraValidacao(id=r.id, modeloId=r.modelo_id, codigo=r.codigo, categoria=r.categoria,
                          descricao=r.descricao, severidade=r.severidade, operacao=r.operacao,
                          parametros=json.loads(r.parametros_json or "{}"), ordem=r.ordem, ativo=r.ativo,
                          alteradoEm=_iso(r.alterado_em), alteradoPor=r.alterado_por)


def listar_regras(db: Session, modelo_id: int) -> list[RegraValidacao]:
    regras = db.execute(select(GestaoRegraValidacao).where(
        GestaoRegraValidacao.modelo_id == modelo_id).order_by(GestaoRegraValidacao.ordem)).scalars().all()
    return [_regra_out(r) for r in regras]


def gravar_regra(db: Session, modelo_id: int, rid: int | None, body: RegraValidacaoIn, usuario: str) -> RegraValidacao:
    import json
    if rid is None:
        existente = db.execute(select(GestaoRegraValidacao).where(
            GestaoRegraValidacao.modelo_id == modelo_id, GestaoRegraValidacao.codigo == body.codigo)).scalars().first()
        if existente is not None:
            raise RegraGestao(f"Já existe uma regra «{body.codigo}» para esta atividade.")
        r = GestaoRegraValidacao(modelo_id=modelo_id, codigo=body.codigo)
        db.add(r)
    else:
        r = db.get(GestaoRegraValidacao, rid)
        if r is None or r.modelo_id != modelo_id:
            raise NaoEncontrado("Regra de validação não encontrada.")
    r.categoria, r.descricao, r.severidade, r.operacao = body.categoria, body.descricao, body.severidade, body.operacao
    r.parametros_json, r.ordem, r.ativo = json.dumps(body.parametros), body.ordem, body.ativo
    r.alterado_por = usuario
    db.commit()
    return _regra_out(r)


def excluir_regra(db: Session, modelo_id: int, rid: int) -> None:
    r = db.get(GestaoRegraValidacao, rid)
    if r is None or r.modelo_id != modelo_id:
        raise NaoEncontrado("Regra de validação não encontrada.")
    db.delete(r)
    db.commit()


# ---------------------------------------------------------------- cadastros de apoio do MIT ----
def _mit_codigo_out(c: GestaoMitCodigo) -> MitCodigo:
    return MitCodigo(id=c.id, campo=c.campo, codigo=c.codigo, significado=c.significado,
                     regimeRelacionado=c.regime_relacionado, ativo=c.ativo, alteradoEm=_iso(c.alterado_em),
                     alteradoPor=c.alterado_por)


def listar_mit_codigos(db: Session) -> list[MitCodigo]:
    return [_mit_codigo_out(c) for c in db.execute(select(GestaoMitCodigo).order_by(
        GestaoMitCodigo.campo, GestaoMitCodigo.codigo)).scalars()]


def gravar_mit_codigo(db: Session, cid: int | None, body: MitCodigoIn, usuario: str) -> MitCodigo:
    if cid is None:
        existente = db.execute(select(GestaoMitCodigo).where(
            GestaoMitCodigo.campo == body.campo, GestaoMitCodigo.codigo == body.codigo)).scalars().first()
        if existente is not None:
            raise RegraGestao(f"Já existe o código «{body.codigo}» para «{body.campo}».")
        c = GestaoMitCodigo(campo=body.campo, codigo=body.codigo)
        db.add(c)
    else:
        c = db.get(GestaoMitCodigo, cid)
        if c is None:
            raise NaoEncontrado("Código não encontrado.")
    c.significado, c.regime_relacionado, c.ativo, c.alterado_por = body.significado, body.regimeRelacionado, body.ativo, usuario
    db.commit()
    return _mit_codigo_out(c)


def excluir_mit_codigo(db: Session, cid: int) -> None:
    c = db.get(GestaoMitCodigo, cid)
    if c is None:
        raise NaoEncontrado("Código não encontrado.")
    db.delete(c)
    db.commit()



def _mit_prazo_out(p: GestaoMitPrazo) -> MitPrazo:
    return MitPrazo(id=p.id, competencia=p.competencia, diaLimiteInterno=p.dia_limite_interno,
                    diaLimiteLegal=p.dia_limite_legal, alteradoEm=_iso(p.alterado_em), alteradoPor=p.alterado_por)


def listar_mit_prazos(db: Session) -> list[MitPrazo]:
    return [_mit_prazo_out(p) for p in db.execute(select(GestaoMitPrazo).order_by(GestaoMitPrazo.competencia)).scalars()]


def gravar_mit_prazo(db: Session, pid: int | None, body: MitPrazoIn, usuario: str) -> MitPrazo:
    if pid is None:
        existente = db.execute(select(GestaoMitPrazo).where(GestaoMitPrazo.competencia == body.competencia)).scalars().first()
        if existente is not None:
            raise RegraGestao(f"Já existe prazo cadastrado para {body.competencia}.")
        p = GestaoMitPrazo(competencia=body.competencia)
        db.add(p)
    else:
        p = db.get(GestaoMitPrazo, pid)
        if p is None:
            raise NaoEncontrado("Prazo não encontrado.")
    p.dia_limite_interno, p.dia_limite_legal, p.alterado_por = body.diaLimiteInterno, body.diaLimiteLegal, usuario
    db.commit()
    return _mit_prazo_out(p)


def excluir_mit_prazo(db: Session, pid: int) -> None:
    p = db.get(GestaoMitPrazo, pid)
    if p is None:
        raise NaoEncontrado("Prazo não encontrado.")
    db.delete(p)
    db.commit()


# ---------------------------------------------------------------- mapeador visual: reaproveitar anexo real ----
def listar_anexos_exemplo(db: Session, tipo_documento_codigo: str, limite: int = 15) -> list[AnexoExemplo]:
    """Anexos já enviados desse tipo de documento, mais recentes primeiro — atalho pra não ter que procurar
    e subir de novo um arquivo que o usuário já mandou para alguma ocorrência."""
    linhas = db.execute(
        select(GestaoAnexo, GestaoOcorrencia.empresa_nome, GestaoOcorrencia.competencia_referencia)
        .join(GestaoEvidencia, GestaoAnexo.evidencia_id == GestaoEvidencia.id)
        .join(GestaoOcorrencia, GestaoEvidencia.ocorrencia_id == GestaoOcorrencia.id)
        .where(GestaoAnexo.tipo_documento_codigo == tipo_documento_codigo)
        .order_by(GestaoAnexo.enviado_em.desc())
        .limit(limite)
    ).all()
    return [
        AnexoExemplo(id=a.id, nomeOriginal=a.nome_original, empresaNome=empresa_nome,
                     competenciaReferencia=competencia_referencia, enviadoEm=_iso(a.enviado_em) or "")
        for a, empresa_nome, competencia_referencia in linhas
    ]


def anexo_exemplo(db: Session, anexo_id: int) -> tuple[GestaoAnexo, GestaoTipoDocumento]:
    """Resolve um anexo + o tipo de documento dele (pelo código), para o mapeador reler o mesmo arquivo já
    enviado em vez de pedir um novo upload."""
    anexo = db.get(GestaoAnexo, anexo_id)
    if anexo is None:
        raise NaoEncontrado("Anexo não encontrado.")
    tipo = db.execute(select(GestaoTipoDocumento).where(
        GestaoTipoDocumento.codigo == anexo.tipo_documento_codigo)).scalars().first()
    if tipo is None:
        raise NaoEncontrado("Tipo de documento não encontrado para este anexo.")
    return anexo, tipo
