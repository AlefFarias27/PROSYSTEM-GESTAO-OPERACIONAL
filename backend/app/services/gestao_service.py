"""Gestão Operacional: certificados digitais, atividades fiscais recorrentes, obrigações fiscais, processos
Tramita e intimações fiscais por empresa. O lado contábil (fechamento do balancete na árvore do plano) fica em
`gestao_balancete_service`.

Quem vê o quê (Central de Acesso, nada fixo no código):
  - gestor = administrador ou quem pode EDITAR a tela «utilitarios/gestao/cadastros» (os cadastros): vê
    todos os registros, alterna «Todos / Meus» e cadastra;
  - os demais veem os registros em que são o responsável **e os de quem está abaixo deles na hierarquia de
    Setores** (`gestao_setor_service.subordinados_de`, vigente hoje — ver `meus_e_subordinados`/
    `visiveis_para`) — na lista, nos indicadores, na busca e ao abrir um registro (outro registro responde
    «não encontrado»). Escolher «Todos» inclui os subordinados; «Meus», só a própria pessoa.
Empresas vêm do Focco (matriz + filiais pela raiz do CNPJ, `focco_service`); o responsável é um usuário
ativo da Central de Acesso.

Recorrência: ao concluir, grava o vencimento original, quando e quem concluiu, e o próximo vencimento anda
pela periodicidade a partir do vencimento programado (não da data em que concluiu). O dia do primeiro
vencimento é a âncora: o dia 31 vira 28/29/30 nos meses curtos e volta a 31 depois.
"""
from datetime import date, datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database_focco import FonteFoccoError
from app.models.gestao import (
    GestaoAtividade, GestaoCertificado, GestaoConclusao, GestaoIntimacao, GestaoObrigacao, GestaoProcesso,
)
from app.repositories import acesso_repository
from app.schemas import SessionUser
from app.schemas_gestao import (
    AcompanhamentoIntimacaoIn, AcompanhamentoProcessoIn, Atividade, AtividadeIn, Certificado, CertificadoIn, Conclusao,
    ConclusaoIn, Contexto, EmpresaGestao, Intimacao, IntimacaoIn, Obrigacao, ObrigacaoIn, Processo, ProcessoIn, Registros,
    UsuarioGestao,
)
from app.services import acesso_service, focco_service
from app.services.acesso_telas import TELA_CADASTROS
from app.services.vencimento_service import avancar, programado  # relocado — ver docstring de vencimento_service


class NaoEncontrado(LookupError):
    pass


class RegraGestao(ValueError):
    pass


# ---------------------------------------------------------------- utilitários ----
def login(u: SessionUser) -> str:
    return acesso_service.normalizar_login(u.username)


def eh_gestor(db: Session, u: SessionUser) -> bool:
    p = acesso_service.permissoes(db, u)
    return p.admin or p.pode((TELA_CADASTROS,), "editar")


def meus_e_subordinados(db: Session, u: SessionUser) -> set[str]:
    """Eu e quem está abaixo de mim na hierarquia de Setores vigente hoje (vazio de subordinados para quem
    não tem ninguém embaixo — o conjunto vira só `{eu}`, igual a hoje)."""
    from app.services import gestao_setor_service as setor_svc
    eu = login(u)
    return {eu} | setor_svc.subordinados_de(db, eu)


def visiveis_para(db: Session, u: SessionUser, escopo: str) -> set[str] | None:
    """Quem esta pessoa pode ver nos registros: `None` = todo mundo (gestor com escopo «todos»); senão, o
    conjunto de logins — ela mesma e, com escopo «todos», quem está abaixo dela na hierarquia (vazio por
    padrão, como hoje, para quem não tem subordinado)."""
    if eh_gestor(db, u) and escopo == "todos":
        return None
    if escopo == "todos":
        return meus_e_subordinados(db, u)
    return {login(u)}


def escopo_visivel(db: Session, u: SessionUser, escopo: str) -> tuple[set[str] | None, str]:
    """`visiveis_para` mais o escopo que REALMENTE foi aplicado, para devolver na resposta: «todos» só quando
    isso muda alguma coisa (gestor, ou quem pediu «todos» e tem subordinado) — senão «meus», mesmo que a
    pessoa tenha pedido «todos» (pedido sem efeito pra quem não é gestor nem tem subordinado, como sempre foi)."""
    visiveis = visiveis_para(db, u, escopo)
    rotulo = "todos" if visiveis is None or (escopo == "todos" and len(visiveis) > 1) else "meus"
    return visiveis, rotulo


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


# ---------------------------------------------------------------- contexto ----
def usuarios(db: Session) -> list[UsuarioGestao]:
    return sorted((UsuarioGestao(username=u.username, nome=u.nome or u.username)
                   for u in acesso_repository.usuarios(db) if u.situacao == "ativo"), key=lambda x: x.nome.lower())


def empresas_focco() -> list[EmpresaGestao]:
    if not settings.focco_configurado:
        raise FonteFoccoError("Focco não configurado no backend.")
    return focco_service.empresas()


def contexto(db: Session, u: SessionUser) -> Contexto:
    from app.services import gestao_empresas_service as emp_svc
    from app.services import gestao_setor_service as setor_svc
    aviso = ""
    try:
        empresas_focco()
    except FonteFoccoError as exc:
        aviso = f"Empresas do Focco indisponíveis agora ({exc}). Os registros continuam acessíveis."
    return Contexto(usuario=login(u), gestor=eh_gestor(db, u), usuarios=usuarios(db), empresas=emp_svc.listar(db),
                    aviso=aviso, setores=setor_svc.setores_para_filtro(db),
                    subordinados=sorted(setor_svc.subordinados_de(db, login(u))))


# ---------------------------------------------------------------- saída ----
def _cert(c: GestaoCertificado) -> Certificado:
    return Certificado(id=c.id, empresa=c.empresa, empresaNome=c.empresa_nome, nome=c.nome, tipo=c.tipo, validade=c.validade,
                       responsavel=c.responsavel, obs=c.obs, alteradoEm=_iso(c.alterado_em), alteradoPor=c.alterado_por)


def _conc(c: GestaoConclusao) -> Conclusao:
    return Conclusao(id=c.id, vencimento=c.vencimento, concluidoEm=_iso(c.concluido_em), concluidoPor=c.concluido_por, obs=c.obs)


def _ativ(a: GestaoAtividade, obrigacoes: dict[int, str], conclusoes: list[GestaoConclusao]) -> Atividade:
    ultima = max(conclusoes, key=lambda c: c.id) if conclusoes else None
    return Atividade(
        id=a.id, empresa=a.empresa, empresaNome=a.empresa_nome, descricao=a.descricao, obrigacaoId=a.obrigacao_id,
        obrigacaoNome=obrigacoes.get(a.obrigacao_id, ""),
        responsavel=a.responsavel, periodicidade=a.periodicidade, primeiroVencimento=a.primeiro_vencimento,
        proximoVencimento=a.proximo_vencimento, obs=a.obs, ultimaConclusao=_conc(ultima) if ultima else None,
        conclusoes=len(conclusoes), alteradoEm=_iso(a.alterado_em), alteradoPor=a.alterado_por,
    )


def _proc(p: GestaoProcesso) -> Processo:
    return Processo(id=p.id, empresa=p.empresa, empresaNome=p.empresa_nome, numero=p.numero, assunto=p.assunto, prazo=p.prazo,
                    situacao=p.situacao, responsavel=p.responsavel, obs=p.obs, alteradoEm=_iso(p.alterado_em),
                    alteradoPor=p.alterado_por)


def _intim(i: GestaoIntimacao) -> Intimacao:
    return Intimacao(id=i.id, empresa=i.empresa, empresaNome=i.empresa_nome, orgao=i.orgao, numero=i.numero, assunto=i.assunto,
                     ciencia=i.ciencia, prazo=i.prazo, situacao=i.situacao, responsavel=i.responsavel, obs=i.obs,
                     alteradoEm=_iso(i.alterado_em), alteradoPor=i.alterado_por)


def _nomes_obrigacoes(db: Session) -> dict[int, str]:
    return {o.id: o.nome for o in db.execute(select(GestaoObrigacao)).scalars()}


def _conclusoes_de(db: Session, ids: list[int]) -> dict[int, list[GestaoConclusao]]:
    saida: dict[int, list[GestaoConclusao]] = {}
    if ids:
        for c in db.execute(select(GestaoConclusao).where(GestaoConclusao.atividade_id.in_(ids))).scalars():
            saida.setdefault(c.atividade_id, []).append(c)
    return saida


def atividade_out(db: Session, a: GestaoAtividade) -> Atividade:
    return _ativ(a, _nomes_obrigacoes(db), _conclusoes_de(db, [a.id]).get(a.id, []))


# ---------------------------------------------------------------- registros ----
def registros(db: Session, u: SessionUser, escopo: str) -> Registros:
    visiveis, escopo_out = escopo_visivel(db, u, escopo)

    def lista(model, ordem):
        q = select(model)
        if visiveis is not None:
            q = q.where(model.responsavel.in_(visiveis))
        return list(db.execute(q.order_by(*ordem)).scalars())

    atividades = lista(GestaoAtividade, (GestaoAtividade.proximo_vencimento, GestaoAtividade.id))
    conclusoes = _conclusoes_de(db, [a.id for a in atividades])
    nomes = _nomes_obrigacoes(db)
    usos = dict(db.execute(select(GestaoAtividade.obrigacao_id, func.count()).where(GestaoAtividade.obrigacao_id.is_not(None))
                           .group_by(GestaoAtividade.obrigacao_id)).all())
    obrigacoes = [Obrigacao(id=o.id, nome=o.nome, esfera=o.esfera, atividades=usos.get(o.id, 0))
                  for o in db.execute(select(GestaoObrigacao).order_by(GestaoObrigacao.nome)).scalars()]
    return Registros(
        escopo=escopo_out,
        obrigacoes=obrigacoes,
        certificados=[_cert(c) for c in lista(GestaoCertificado, (GestaoCertificado.validade, GestaoCertificado.id))],
        atividades=[_ativ(a, nomes, conclusoes.get(a.id, [])) for a in atividades],
        processos=[_proc(p) for p in lista(GestaoProcesso, (GestaoProcesso.prazo, GestaoProcesso.id))],
        intimacoes=[_intim(i) for i in lista(GestaoIntimacao, (GestaoIntimacao.prazo, GestaoIntimacao.id))],
    )


def _visivel(db: Session, model, rid: int, u: SessionUser):
    """O registro, se a pessoa pode vê-lo (gestor vê todos; os demais, se são o responsável ou um
    subordinado é); senão «não encontrado»."""
    r = db.get(model, rid)
    if r is None or (r.responsavel not in meus_e_subordinados(db, u) and not eh_gestor(db, u)):
        raise NaoEncontrado("Registro não encontrado.")
    return r


# ---------------------------------------------------------------- acompanhamento ----
def conclusoes(db: Session, u: SessionUser, aid: int) -> list[Conclusao]:
    _visivel(db, GestaoAtividade, aid, u)
    q = select(GestaoConclusao).where(GestaoConclusao.atividade_id == aid).order_by(GestaoConclusao.id.desc())
    return [_conc(c) for c in db.execute(q).scalars()]


def concluir(db: Session, u: SessionUser, aid: int, body: ConclusaoIn) -> Atividade:
    a = _visivel(db, GestaoAtividade, aid, u)
    vencimento_concluido = a.proximo_vencimento
    db.add(GestaoConclusao(atividade_id=a.id, vencimento=vencimento_concluido, concluido_em=datetime.now(timezone.utc),
                           concluido_por=login(u), obs=body.obs))
    a.proximo_vencimento = avancar(a.proximo_vencimento, a.periodicidade, a.dia_ancora)
    db.commit()
    # Vínculo com o Planejamento de Atividades (Fase 3) — nunca falha a conclusão em si, ver docstring do módulo.
    from app.services import gestao_sync_service
    gestao_sync_service.sincronizar(db, "atividade_fiscal", str(a.id), vencimento_concluido[:7], "concluida")
    return atividade_out(db, a)


def desfazer(db: Session, u: SessionUser, aid: int) -> Atividade:
    """Desfaz a última conclusão: o vencimento dela volta a ser o próximo."""
    a = _visivel(db, GestaoAtividade, aid, u)
    ultima = db.execute(select(GestaoConclusao).where(GestaoConclusao.atividade_id == aid)
                        .order_by(GestaoConclusao.id.desc()).limit(1)).scalar_one_or_none()
    if ultima is None:
        raise RegraGestao("Esta atividade ainda não tem conclusão para desfazer.")
    vencimento_desfeito = ultima.vencimento
    a.proximo_vencimento = ultima.vencimento
    db.delete(ultima)
    db.commit()
    from app.services import gestao_sync_service
    gestao_sync_service.sincronizar(db, "atividade_fiscal", str(a.id), vencimento_desfeito[:7], "pendente")
    return atividade_out(db, a)


def acompanhar_processo(db: Session, u: SessionUser, pid: int, body: AcompanhamentoProcessoIn) -> Processo:
    p = _visivel(db, GestaoProcesso, pid, u)
    p.situacao, p.prazo, p.obs, p.alterado_por = body.situacao, body.prazo, body.obs, login(u)
    db.commit()
    from app.services import gestao_sync_service
    gestao_sync_service.sincronizar(db, "processo_tramita", str(p.id), "", p.situacao)
    return _proc(p)


def acompanhar_intimacao(db: Session, u: SessionUser, iid: int, body: AcompanhamentoIntimacaoIn) -> Intimacao:
    i = _visivel(db, GestaoIntimacao, iid, u)
    i.situacao, i.obs, i.alterado_por = body.situacao, body.obs, login(u)
    db.commit()
    from app.services import gestao_sync_service
    gestao_sync_service.sincronizar(db, "intimacao", str(i.id), "", i.situacao)
    return _intim(i)


# ---------------------------------------------------------------- cadastros (gestor) ----
def responsavel_ativo(db: Session, username: str) -> str:
    alvo = acesso_service.normalizar_login(username)
    if not any(x.username == alvo for x in usuarios(db)):
        raise RegraGestao("O responsável precisa ser um usuário ativo da Central de Acesso.")
    return alvo


def _nome_empresa(db: Session, chave: str, atual: str = "") -> str:
    from app.services import gestao_empresas_service as emp_svc
    return next((e.nome for e in emp_svc.listar(db) if e.chave == chave), atual or f"Empresa {chave}")


def _obter(db: Session, model, rid: int):
    r = db.get(model, rid)
    if r is None:
        raise NaoEncontrado("Registro não encontrado.")
    return r


def gravar_obrigacao(db: Session, oid: int | None, body: ObrigacaoIn, usuario: str) -> Obrigacao:
    nome_igual = db.execute(select(GestaoObrigacao).where(func.lower(GestaoObrigacao.nome) == body.nome.lower())).scalars().first()
    if nome_igual and nome_igual.id != oid:
        raise RegraGestao(f"Já existe a obrigação «{nome_igual.nome}».")
    o = _obter(db, GestaoObrigacao, oid) if oid else GestaoObrigacao()
    o.nome, o.esfera, o.alterado_por = body.nome, body.esfera, usuario
    if not oid:
        db.add(o)
    db.commit()
    return Obrigacao(id=o.id, nome=o.nome, esfera=o.esfera)


def excluir_obrigacao(db: Session, oid: int) -> None:
    o = _obter(db, GestaoObrigacao, oid)
    if db.execute(select(func.count()).select_from(GestaoAtividade).where(GestaoAtividade.obrigacao_id == oid)).scalar():
        raise RegraGestao("Há atividades fiscais com esta obrigação: exclua ou troque a obrigação delas antes.")
    db.delete(o)
    db.commit()


def gravar_certificado(db: Session, cid: int | None, body: CertificadoIn, usuario: str) -> Certificado:
    c = _obter(db, GestaoCertificado, cid) if cid else GestaoCertificado()
    c.empresa_nome = _nome_empresa(db, body.empresa, c.empresa_nome if c.empresa == body.empresa else "")
    c.empresa, c.nome, c.tipo, c.validade, c.obs = body.empresa, body.nome, body.tipo, body.validade, body.obs
    c.responsavel, c.alterado_por = responsavel_ativo(db, body.responsavel), usuario
    if not cid:
        db.add(c)
    db.commit()
    return _cert(c)


def gravar_atividade(db: Session, aid: int | None, body: AtividadeIn, usuario: str) -> Atividade:
    a = _obter(db, GestaoAtividade, aid) if aid else GestaoAtividade()
    if db.get(GestaoObrigacao, body.obrigacaoId) is None:
        raise RegraGestao("Obrigação não encontrada no cadastro.")
    feitas = len(_conclusoes_de(db, [aid]).get(aid, [])) if aid else 0
    a.empresa_nome = _nome_empresa(db, body.empresa, a.empresa_nome if a.empresa == body.empresa else "")
    a.empresa, a.descricao, a.obrigacao_id = body.empresa, body.descricao, body.obrigacaoId
    a.responsavel, a.periodicidade, a.obs, a.alterado_por = responsavel_ativo(db, body.responsavel), body.periodicidade, body.obs, usuario
    # Primeiro vencimento e periodicidade definem a agenda: o próximo é o primeiro avançado pelas conclusões feitas.
    a.primeiro_vencimento, a.dia_ancora = body.primeiroVencimento, date.fromisoformat(body.primeiroVencimento).day
    a.proximo_vencimento = programado(body.primeiroVencimento, body.periodicidade, feitas)
    if not aid:
        db.add(a)
    db.commit()
    return atividade_out(db, a)


def gravar_processo(db: Session, pid: int | None, body: ProcessoIn, usuario: str) -> Processo:
    p = _obter(db, GestaoProcesso, pid) if pid else GestaoProcesso()
    p.empresa_nome = _nome_empresa(db, body.empresa, p.empresa_nome if p.empresa == body.empresa else "")
    p.empresa, p.numero, p.assunto, p.prazo, p.situacao, p.obs = body.empresa, body.numero, body.assunto, body.prazo, body.situacao, body.obs
    p.responsavel, p.alterado_por = responsavel_ativo(db, body.responsavel), usuario
    if not pid:
        db.add(p)
    db.commit()
    return _proc(p)


def gravar_intimacao(db: Session, iid: int | None, body: IntimacaoIn, usuario: str) -> Intimacao:
    if body.prazo < body.ciencia:
        raise RegraGestao("O prazo de resposta não pode ser anterior à data da ciência.")
    i = _obter(db, GestaoIntimacao, iid) if iid else GestaoIntimacao()
    i.empresa_nome = _nome_empresa(db, body.empresa, i.empresa_nome if i.empresa == body.empresa else "")
    i.empresa, i.orgao, i.numero, i.assunto, i.ciencia, i.prazo = body.empresa, body.orgao, body.numero, body.assunto, body.ciencia, body.prazo
    i.situacao, i.obs, i.responsavel, i.alterado_por = body.situacao, body.obs, responsavel_ativo(db, body.responsavel), usuario
    if not iid:
        db.add(i)
    db.commit()
    return _intim(i)


def excluir(db: Session, model, rid: int) -> None:
    r = _obter(db, model, rid)
    if model is GestaoAtividade:
        db.execute(delete(GestaoConclusao).where(GestaoConclusao.atividade_id == rid))
    db.delete(r)
    db.commit()
