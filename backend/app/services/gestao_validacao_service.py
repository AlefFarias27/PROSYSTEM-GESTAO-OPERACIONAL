"""Orquestração do motor de validação: pega os anexos já enviados numa evidência, extrai os campos (via
`gestao_extracao_service`), monta o `Contexto` (cadastro da empresa, mapeamentos MIT, execuções anteriores)
e roda as regras ativas do modelo (via `gestao_regras_service`), gravando `GestaoValidacaoExecucao` +
`GestaoValidacaoItem`. `_bloqueios_para_concluir` (em `gestao_execucao_service.py`) usa o resultado para
travar a conclusão enquanto a última execução estiver reprovada e não liberada pelo gestor.
"""
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.gestao import GestaoEmpresa
from app.models.gestao_planejamento import GestaoAnexo, GestaoEvidencia, GestaoOcorrencia
from app.models.gestao_validacao import (
    GestaoMitCodigo, GestaoMitContaTributo, GestaoMitPrazo, GestaoRegraValidacao, GestaoTipoDocumento,
    GestaoTipoDocumentoCampo, GestaoValidacaoExecucao, GestaoValidacaoItem,
)
from app.schemas import SessionUser
from app.schemas_gestao_validacao import ValidacaoExecucao, ValidacaoItem
from app.services import gestao_armazenamento_service as armazenamento
from app.services import gestao_execucao_service as exec_svc
from app.services import gestao_extracao_service as extracao
from app.services import gestao_regras_service as regras_svc
from app.services import gestao_service as gs
from app.services.gestao_execucao_service import SemPermissao
from app.services.gestao_service import NaoEncontrado, RegraGestao


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _tipos_e_campos(db: Session, modelo_id: int) -> list[tuple[GestaoTipoDocumento, list[GestaoTipoDocumentoCampo]]]:
    tipos = db.execute(select(GestaoTipoDocumento).where(
        GestaoTipoDocumento.modelo_id == modelo_id, GestaoTipoDocumento.ativo.is_(True),
    ).order_by(GestaoTipoDocumento.id)).scalars().all()
    saida = []
    for t in tipos:
        campos = db.execute(select(GestaoTipoDocumentoCampo).where(
            GestaoTipoDocumentoCampo.tipo_documento_id == t.id,
        ).order_by(GestaoTipoDocumentoCampo.ordem)).scalars().all()
        saida.append((t, campos))
    return saida


def _ultimo_anexo(db: Session, evidencia_id: int, tipo_documento_codigo: str) -> GestaoAnexo | None:
    return db.execute(select(GestaoAnexo).where(
        GestaoAnexo.evidencia_id == evidencia_id, GestaoAnexo.tipo_documento_codigo == tipo_documento_codigo,
    ).order_by(GestaoAnexo.versao.desc())).scalars().first()


def _extrair(tipo: GestaoTipoDocumento, campos: list[GestaoTipoDocumentoCampo], conteudo: bytes) -> dict[str, Any]:
    if tipo.formato == "xml":
        return extracao.extrair_xml(conteudo, campos)
    return extracao.extrair_pdf(conteudo, campos)


def _hash_duplicado_em(db: Session, anexo: GestaoAnexo, empresa: str, competencia: str) -> str | None:
    q = (
        select(GestaoOcorrencia.empresa, GestaoOcorrencia.empresa_nome, GestaoOcorrencia.competencia_referencia)
        .join(GestaoEvidencia, GestaoEvidencia.ocorrencia_id == GestaoOcorrencia.id)
        .join(GestaoAnexo, GestaoAnexo.evidencia_id == GestaoEvidencia.id)
        .where(GestaoAnexo.hash_sha256 == anexo.hash_sha256, GestaoAnexo.id != anexo.id)
    )
    for emp, emp_nome, comp in db.execute(q):
        if emp != empresa or comp != competencia:
            return f"{emp_nome or emp} ({comp})"
    return None


def _codigos(db: Session) -> dict[tuple[str, str], dict[str, str]]:
    saida: dict[tuple[str, str], dict[str, str]] = {}
    for c in db.execute(select(GestaoMitCodigo).where(GestaoMitCodigo.ativo.is_(True))).scalars():
        saida[(c.campo, c.codigo)] = {"significado": c.significado, "regimeRelacionado": c.regime_relacionado or ""}
    return saida


def _conta_tributo(db: Session) -> dict[tuple[str, str], str]:
    return {(c.empresa, c.tributo): c.conta for c in db.execute(select(GestaoMitContaTributo)).scalars()}


def _prazo(db: Session, competencia: str) -> dict[str, int | None] | None:
    p = db.execute(select(GestaoMitPrazo).where(GestaoMitPrazo.competencia == competencia)).scalars().first()
    if p is None:
        return None
    return {"diaLimiteInterno": p.dia_limite_interno, "diaLimiteLegal": p.dia_limite_legal}


def _documentos_da_evidencia(
    db: Session, evidencia_id: int, tipos: list[tuple[GestaoTipoDocumento, list[GestaoTipoDocumentoCampo]]],
    *, versao_maxima: dict[str, int] | None = None,
) -> tuple[dict[str, Any], dict[str, str], dict[str, GestaoAnexo]]:
    documentos: dict[str, Any] = {}
    erros: dict[str, str] = {}
    anexos_usados: dict[str, GestaoAnexo] = {}
    for tipo, campos in tipos:
        q = select(GestaoAnexo).where(
            GestaoAnexo.evidencia_id == evidencia_id, GestaoAnexo.tipo_documento_codigo == tipo.codigo,
        )
        if versao_maxima is not None and tipo.codigo in versao_maxima:
            q = q.where(GestaoAnexo.versao < versao_maxima[tipo.codigo])
        anexo = db.execute(q.order_by(GestaoAnexo.versao.desc())).scalars().first()
        if anexo is None:
            if tipo.obrigatorio and versao_maxima is None:
                erros[tipo.codigo] = f"«{tipo.nome}» ainda não foi anexado."
            continue
        anexos_usados[tipo.codigo] = anexo
        try:
            documentos[tipo.codigo] = _extrair(tipo, campos, armazenamento.ler(anexo.caminho))
        except extracao.ErroExtracao as exc:
            erros[tipo.codigo] = str(exc)
        except OSError:
            erros[tipo.codigo] = "Arquivo não encontrado no armazenamento — reenvie o documento."
    return documentos, erros, anexos_usados


def _execucoes_mesmo_ano(db: Session, modelo_id: int, empresa: str, competencia: str, excluir_ocorrencia_id: int) -> list[dict[str, Any]]:
    ano = competencia[:4]
    irmas = db.execute(select(GestaoOcorrencia).where(
        GestaoOcorrencia.modelo_id == modelo_id, GestaoOcorrencia.empresa == empresa,
        GestaoOcorrencia.competencia_referencia.like(f"{ano}-%"), GestaoOcorrencia.id != excluir_ocorrencia_id,
    )).scalars().all()
    if not irmas:
        return []
    tipos = _tipos_e_campos(db, modelo_id)
    saida = []
    for o in irmas:
        evidencias = db.execute(select(GestaoEvidencia).where(GestaoEvidencia.ocorrencia_id == o.id)).scalars().all()
        documentos: dict[str, Any] = {}
        for ev in evidencias:
            parcial, _erros, _anexos = _documentos_da_evidencia(db, ev.id, tipos)
            documentos.update(parcial)
        if documentos:
            saida.append({"competencia": o.competencia_referencia, "documentos": documentos})
    return saida


def _execucao_out(db: Session, execucao: GestaoValidacaoExecucao) -> ValidacaoExecucao:
    itens = db.execute(select(GestaoValidacaoItem).where(
        GestaoValidacaoItem.execucao_id == execucao.id,
    ).order_by(GestaoValidacaoItem.ordem)).scalars().all()
    return ValidacaoExecucao(
        id=execucao.id, evidenciaId=execucao.evidencia_id, versao=execucao.versao,
        resultadoGeral=execucao.resultado_geral, executadoPor=execucao.executado_por,
        executadoEm=_iso(execucao.executado_em) or "", liberadoPor=execucao.liberado_por,
        liberadoMotivo=execucao.liberado_motivo, liberadoEm=_iso(execucao.liberado_em),
        itens=[
            ValidacaoItem(
                codigo=i.codigo, categoria=i.categoria, severidade=i.severidade, status=i.status,
                descricao=i.descricao, valorEsperado=i.valor_esperado, valorEncontrado=i.valor_encontrado,
                origem=i.origem, orientacao=i.orientacao,
            )
            for i in itens
        ],
    )


def validar_evidencia(db: Session, u: SessionUser, oid: int, eid: int, motivo_retificacao: str = "") -> ValidacaoExecucao:
    o = exec_svc.ocorrencia_visivel(db, u, oid)
    if not exec_svc.pode_executar(db, u, o):
        raise SemPermissao("Só o responsável pela ocorrência ou o gestor roda a validação.")
    exec_svc.evidencia_da_ocorrencia(db, oid, eid)

    modelo_id = o.modelo_id
    regras = db.execute(select(GestaoRegraValidacao).where(
        GestaoRegraValidacao.modelo_id == modelo_id, GestaoRegraValidacao.ativo.is_(True),
    ).order_by(GestaoRegraValidacao.ordem)).scalars().all()
    if not regras:
        raise RegraGestao("Esta atividade não tem regras de validação configuradas.")

    tipos = _tipos_e_campos(db, modelo_id)
    documentos, erros_documento, anexos_usados = _documentos_da_evidencia(db, eid, tipos)

    hash_duplicado_em: dict[str, str] = {}
    for codigo, anexo in anexos_usados.items():
        onde = _hash_duplicado_em(db, anexo, o.empresa, o.competencia_referencia)
        if onde:
            hash_duplicado_em[codigo] = onde

    empresa_cad = db.execute(select(GestaoEmpresa).where(GestaoEmpresa.chave == o.empresa)).scalars().first()

    versao_anterior = db.execute(select(func.max(GestaoValidacaoExecucao.versao)).where(
        GestaoValidacaoExecucao.evidencia_id == eid,
    )).scalar() or 0
    execucao_anterior_documentos = None
    if versao_anterior:
        versao_maxima = {codigo: anexo.versao for codigo, anexo in anexos_usados.items()}
        execucao_anterior_documentos, _erros_ant, _anexos_ant = _documentos_da_evidencia(
            db, eid, tipos, versao_maxima=versao_maxima)

    ctx = regras_svc.Contexto(
        empresa=o.empresa, empresa_regime=empresa_cad.regime_tributario if empresa_cad else None,
        competencia=o.competencia_referencia, documentos=documentos, erros_documento=erros_documento,
        hash_duplicado_em=hash_duplicado_em, codigos=_codigos(db), conta_tributo=_conta_tributo(db),
        saldo_conta=lambda conta: None, prazo=_prazo(db, o.competencia_referencia),
        execucoes_mesmo_ano=_execucoes_mesmo_ano(db, modelo_id, o.empresa, o.competencia_referencia, oid),
        execucao_anterior_documentos=execucao_anterior_documentos, motivo_retificacao=motivo_retificacao,
        versao_atual=versao_anterior + 1,
    )
    avaliados = [(r, regras_svc.avaliar_regra(r, ctx)) for r in regras]
    geral = regras_svc.resultado_geral(avaliados)

    execucao = GestaoValidacaoExecucao(
        evidencia_id=eid, versao=versao_anterior + 1, resultado_geral=geral, executado_por=gs.login(u))
    db.add(execucao)
    db.flush()
    for ordem, (regra, resultado) in enumerate(avaliados):
        db.add(GestaoValidacaoItem(
            execucao_id=execucao.id, codigo=regra.codigo, categoria=regra.categoria, severidade=regra.severidade,
            status=resultado.status, descricao=resultado.descricao, valor_esperado=resultado.valor_esperado,
            valor_encontrado=resultado.valor_encontrado, origem=resultado.origem, orientacao=resultado.orientacao,
            ordem=ordem,
        ))
    db.commit()
    return _execucao_out(db, execucao)


def listar_execucoes(db: Session, u: SessionUser, oid: int, eid: int) -> list[ValidacaoExecucao]:
    exec_svc.ocorrencia_visivel(db, u, oid)
    exec_svc.evidencia_da_ocorrencia(db, oid, eid)
    execucoes = db.execute(select(GestaoValidacaoExecucao).where(
        GestaoValidacaoExecucao.evidencia_id == eid,
    ).order_by(GestaoValidacaoExecucao.versao.desc())).scalars().all()
    return [_execucao_out(db, e) for e in execucoes]


def liberar_excecao(db: Session, u: SessionUser, oid: int, eid: int, vid: int, motivo: str) -> ValidacaoExecucao:
    exec_svc.ocorrencia_visivel(db, u, oid)
    if not gs.eh_gestor(db, u):
        raise SemPermissao("Só o gestor libera uma validação reprovada.")
    exec_svc.evidencia_da_ocorrencia(db, oid, eid)
    execucao = db.get(GestaoValidacaoExecucao, vid)
    if execucao is None or execucao.evidencia_id != eid:
        raise NaoEncontrado("Execução de validação não encontrada.")
    execucao.liberado_por = gs.login(u)
    execucao.liberado_motivo = motivo
    execucao.liberado_em = datetime.now(timezone.utc)
    db.commit()
    return _execucao_out(db, execucao)
