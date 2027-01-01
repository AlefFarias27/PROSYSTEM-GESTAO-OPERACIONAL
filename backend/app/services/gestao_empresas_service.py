"""Planejamento de Atividades › cadastro central de empresas (grupo Focco + TopManager + avulsas), com regime
tributário.

`listar()` é a fonte única de "todas as empresas": usada por `gestao_service.contexto()` (beneficia também
Certificados/Processos/Intimações, que leem a mesma lista) e por `gestao_planejamento_service.gerar_previa`.
Mescla o cadastro local (`gestao_empresas`) com o Focco e o TopManager ao vivo, sincronizando nome/cnpj de volta
quando a fonte responde (sync-on-read) — mesmo padrão já usado em `gestao_service._nome_empresa`/
`gestao_catalogo_service._nome_empresa`. Uma empresa do TopManager cuja raiz de CNPJ já aparece no Focco nunca
entra (é a mesma empresa, só que o Focco já fecha o balancete dela).

Mudar o regime tributário de uma empresa dispara `sincronizar_perfil_do_regime`: fecha a vigência do vínculo com
o perfil "dono" do regime antigo (se houver) e abre um vínculo novo com o perfil do regime atual (se já
cadastrado) — exatamente o que o gestor faria à mão em "Perfis e exceções" da empresa.
"""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database_focco import FonteFoccoError
from app.database_topmanager import FonteTopManagerError
from app.models.gestao import GestaoEmpresa, GestaoEmpresaEstabelecimento, GestaoEmpresaInscricao
from app.models.gestao_planejamento import GestaoEmpresaPerfil, GestaoPerfil
from app.schemas_gestao import (
    EmpresaEstabelecimento,
    EmpresaEstabelecimentoIn,
    EmpresaGestao,
    EmpresaIn,
    EmpresaInscricao,
    EmpresaInscricaoIn,
)
from app.services import gestao_service as gs
from app.services import topmanager_service as tm_svc
from app.services.gestao_service import NaoEncontrado, RegraGestao

# Faixa reservada para chaves mintadas de empresas avulsas — nunca colide com um código real do Focco (nos dados
# vistos, códigos de empresa são números pequenos) nem com a faixa do TopManager (`topmanager_service.
# FAIXA_TOPMANAGER`), e continua passando no regex `^\d{1,20}$` usado em todo o sistema para "empresa", sem
# exigir nenhuma mudança em Certificados/Processos/Intimações.
_FAIXA_AVULSA = 9_000_000_000


def _raiz_cnpj(cnpj: str) -> str:
    return "".join(c for c in cnpj if c.isdigit())[:8]


def _obter(db: Session, eid: int) -> GestaoEmpresa:
    e = db.get(GestaoEmpresa, eid)
    if e is None:
        raise NaoEncontrado("Empresa não encontrada.")
    return e


def _out(e: GestaoEmpresa, sub_empresas: list[int]) -> EmpresaGestao:
    return EmpresaGestao(id=e.id, chave=e.chave, nome=e.nome, cnpj=e.cnpj, empresas=sub_empresas,
                         origem=e.origem, regimeTributario=e.regime_tributario, ativo=e.ativo, obs=e.obs)


def listar(db: Session) -> list[EmpresaGestao]:
    """Todas as empresas (Focco + TopManager ao vivo, e avulsas cadastradas), com o regime/ativo/obs do cadastro
    local. Toda empresa do Focco ou do TopManager ainda não cadastrada localmente é criada aqui (sync-on-read);
    nome/cnpj divergentes são atualizados. Uma empresa do TopManager com a mesma raiz de CNPJ de uma do Focco é
    descartada (já está representada pela do Focco). Empresas avulsas vêm só do cadastro local. Ordem: Focco (como
    vem de lá, para quem já depende dela) + TopManager (por nome) + avulsas (por nome)."""
    locais = {e.chave: e for e in db.execute(select(GestaoEmpresa)).scalars()}
    try:
        focco = gs.empresas_focco()
    except FonteFoccoError:
        focco = []
    try:
        topmanager = tm_svc.empresas()
    except FonteTopManagerError:
        topmanager = []

    mudou = False
    saida: list[EmpresaGestao] = []
    for f in focco:
        e = locais.get(f.chave)
        if e is None:
            e = GestaoEmpresa(chave=f.chave, origem="focco", nome=f.nome, cnpj=f.cnpj)
            db.add(e)
            db.flush()  # aplica os defaults (ativo, obs) e gera o id antes de montar a saída
            locais[f.chave] = e
            mudou = True
        elif e.nome != f.nome or e.cnpj != f.cnpj:
            e.nome, e.cnpj = f.nome, f.cnpj
            mudou = True
        saida.append(_out(e, f.empresas))

    raizes_focco = {_raiz_cnpj(f.cnpj) for f in focco}
    novas_topmanager = []
    for t in topmanager:
        if _raiz_cnpj(t.cnpj) in raizes_focco:
            continue
        e = locais.get(t.chave)
        if e is None:
            e = GestaoEmpresa(chave=t.chave, origem="topmanager", nome=t.nome, cnpj=t.cnpj)
            db.add(e)
            db.flush()
            locais[t.chave] = e
            mudou = True
        elif e.nome != t.nome or e.cnpj != t.cnpj:
            e.nome, e.cnpj = t.nome, t.cnpj
            mudou = True
        novas_topmanager.append(e)
    if mudou:
        db.commit()
    saida.extend(_out(e, []) for e in sorted(novas_topmanager, key=lambda e: e.nome.lower()))

    avulsas = sorted((e for e in locais.values() if e.origem == "avulsa"), key=lambda e: e.nome.lower())
    saida.extend(_out(e, []) for e in avulsas)
    return saida


def gravar(db: Session, eid: int | None, body: EmpresaIn, usuario: str) -> EmpresaGestao:
    if eid is None:
        e = GestaoEmpresa(origem="avulsa", chave="", nome=body.nome, cnpj=body.cnpj, regime_tributario=body.regimeTributario,
                          ativo=body.ativo, obs=body.obs, alterado_por=usuario)
        db.add(e)
        db.flush()  # obtém e.id p/ mintar a chave
        e.chave = str(_FAIXA_AVULSA + e.id)
        regime_mudou = body.regimeTributario is not None
    else:
        e = _obter(db, eid)
        if e.origem == "avulsa":
            e.nome, e.cnpj = body.nome, body.cnpj
        regime_mudou = e.regime_tributario != body.regimeTributario
        e.regime_tributario, e.ativo, e.obs, e.alterado_por = body.regimeTributario, body.ativo, body.obs, usuario
    db.commit()
    if regime_mudou:
        sincronizar_perfil_do_regime(db, e, usuario)
    return _out(e, [])


def _em_uso_no_legado(db: Session, chave: str) -> bool:
    from app.models.gestao import GestaoCertificado, GestaoIntimacao, GestaoProcesso
    from app.models.gestao_planejamento import (
        GestaoEmpresaAtivExcecao, GestaoMapeamentoLegado, GestaoOcorrencia, GestaoPlanejamentoItem,
    )
    for model in (GestaoCertificado, GestaoProcesso, GestaoIntimacao, GestaoEmpresaAtivExcecao,
                  GestaoPlanejamentoItem, GestaoOcorrencia, GestaoMapeamentoLegado):
        if db.execute(select(model).where(model.empresa == chave)).scalars().first():
            return True
    return False


def excluir(db: Session, eid: int) -> None:
    e = _obter(db, eid)
    if e.origem in ("focco", "topmanager"):
        raise RegraGestao("Empresas do grupo (Focco/TopManager) não podem ser excluídas — inative-a se não usa mais.")
    em_uso = db.execute(select(GestaoEmpresaPerfil).where(GestaoEmpresaPerfil.empresa == e.chave)).scalars().first()
    if em_uso or _em_uso_no_legado(db, e.chave):
        raise RegraGestao("Esta empresa está em uso em algum cadastro: remova os vínculos antes de excluir.")
    db.delete(e)
    db.commit()


def listar_inscricoes(db: Session, empresa: str) -> list[EmpresaInscricao]:
    q = select(GestaoEmpresaInscricao).where(GestaoEmpresaInscricao.empresa == empresa).order_by(
        GestaoEmpresaInscricao.uf, GestaoEmpresaInscricao.vigencia_inicio.desc())
    return [
        EmpresaInscricao(id=r.id, empresa=r.empresa, uf=r.uf, inscricao=r.inscricao,
                          vigenciaInicio=r.vigencia_inicio, vigenciaFim=r.vigencia_fim)
        for r in db.execute(q).scalars()
    ]


def gravar_inscricao(db: Session, empresa: str, body: EmpresaInscricaoIn, usuario: str) -> list[EmpresaInscricao]:
    """Histórico por vigência (mesmo molde de `gestao_catalogo_service.gravar_empresa_perfil`): upsert pela
    chave natural empresa+uf+vigenciaInicio — trocar a inscrição de um estado nunca edita a vigência antiga,
    só fecha ela (`vigenciaFim`) e cria uma linha nova com `vigenciaInicio` diferente."""
    r = db.execute(select(GestaoEmpresaInscricao).where(
        GestaoEmpresaInscricao.empresa == empresa, GestaoEmpresaInscricao.uf == body.uf,
        GestaoEmpresaInscricao.vigencia_inicio == body.vigenciaInicio)).scalars().first()
    if r is None:
        r = GestaoEmpresaInscricao(empresa=empresa, uf=body.uf, vigencia_inicio=body.vigenciaInicio)
        db.add(r)
    r.inscricao, r.vigencia_fim, r.alterado_por = body.inscricao, body.vigenciaFim, usuario
    db.commit()
    return listar_inscricoes(db, empresa)


def excluir_inscricao(db: Session, empresa: str, rid: int) -> list[EmpresaInscricao]:
    r = db.get(GestaoEmpresaInscricao, rid)
    if r is None or r.empresa != empresa:
        raise NaoEncontrado("Inscrição estadual não encontrada.")
    db.delete(r)
    db.commit()
    return listar_inscricoes(db, empresa)


def listar_estabelecimentos(db: Session, empresa: str) -> list[EmpresaEstabelecimento]:
    q = select(GestaoEmpresaEstabelecimento).where(
        GestaoEmpresaEstabelecimento.empresa == empresa).order_by(GestaoEmpresaEstabelecimento.apelido)
    return [
        EmpresaEstabelecimento(id=r.id, empresa=r.empresa, cnpj=r.cnpj, uf=r.uf, apelido=r.apelido,
                                foccoEmpresaId=r.focco_empresa_id)
        for r in db.execute(q).scalars()
    ]


def gravar_estabelecimento(db: Session, empresa: str, body: EmpresaEstabelecimentoIn, usuario: str) -> list[EmpresaEstabelecimento]:
    cnpj = "".join(c for c in body.cnpj if c.isdigit())
    r = db.execute(select(GestaoEmpresaEstabelecimento).where(
        GestaoEmpresaEstabelecimento.empresa == empresa, GestaoEmpresaEstabelecimento.cnpj == cnpj)).scalars().first()
    outro = db.execute(select(GestaoEmpresaEstabelecimento).where(
        GestaoEmpresaEstabelecimento.empresa == empresa, GestaoEmpresaEstabelecimento.apelido == body.apelido,
        GestaoEmpresaEstabelecimento.cnpj != cnpj)).scalars().first()
    if outro is not None:
        raise RegraGestao(f"Já existe um estabelecimento com o apelido «{body.apelido}» nesta empresa.")
    if r is None:
        r = GestaoEmpresaEstabelecimento(empresa=empresa, cnpj=cnpj)
        db.add(r)
    r.uf, r.apelido, r.focco_empresa_id, r.alterado_por = body.uf, body.apelido, body.foccoEmpresaId, usuario
    db.commit()
    return listar_estabelecimentos(db, empresa)


def excluir_estabelecimento(db: Session, empresa: str, rid: int) -> list[EmpresaEstabelecimento]:
    r = db.get(GestaoEmpresaEstabelecimento, rid)
    if r is None or r.empresa != empresa:
        raise NaoEncontrado("Estabelecimento não encontrado.")
    db.delete(r)
    db.commit()
    return listar_estabelecimentos(db, empresa)


def sincronizar_perfil_do_regime(db: Session, e: GestaoEmpresa, usuario: str) -> None:
    """Reflete o regime tributário da empresa no vínculo empresa↔perfil: fecha a vigência de qualquer perfil
    "de regime" diferente do novo e sugere o vínculo com o perfil do novo regime, se já cadastrado — como
    "pendente" (fila de decisão do gestor; `status != "vinculada"` nunca entra na resolução de hierarquia nem na
    geração da prévia). Perfis sem regime (genéricos) nunca são tocados — continuam 100% manuais, exatamente
    como hoje. Um par (empresa, perfil) já decidido `nao_aplica` nunca é sugerido de novo — a automação respeita
    uma rejeição explícita permanentemente."""
    hoje, ontem = date.today().isoformat(), (date.today() - timedelta(days=1)).isoformat()
    perfis_por_id = {p.id: p for p in db.execute(select(GestaoPerfil)).scalars()}
    vinculos = db.execute(select(GestaoEmpresaPerfil).where(GestaoEmpresaPerfil.empresa == e.chave)).scalars().all()

    for v in vinculos:
        perfil = perfis_por_id.get(v.perfil_id)
        if perfil is None or perfil.regime_tributario is None or perfil.regime_tributario == e.regime_tributario:
            continue
        if v.status == "nao_aplica":
            continue  # decisão permanente do gestor: não mexe
        if v.status == "pendente":
            db.delete(v)  # nunca foi confirmado: a sugestão ficou obsoleta, não há histórico real a preservar
            continue
        if v.vigencia_fim and v.vigencia_fim < hoje:
            continue  # já estava fechado
        # Nunca antes do início (vínculo criado hoje ou vigente desde sempre): preserva o histórico em vez de
        # produzir uma vigência invertida (fim < início).
        v.vigencia_fim = max(ontem, v.vigencia_inicio) if v.vigencia_inicio else ontem
        v.alterado_por = usuario

    novo_perfil = next((p for p in perfis_por_id.values() if p.regime_tributario == e.regime_tributario), None) if e.regime_tributario else None
    if novo_perfil is not None:
        ja_rejeitado = db.execute(select(GestaoEmpresaPerfil).where(
            GestaoEmpresaPerfil.empresa == e.chave, GestaoEmpresaPerfil.perfil_id == novo_perfil.id,
            GestaoEmpresaPerfil.status == "nao_aplica")).scalars().first()
        if ja_rejeitado is None:
            r = db.execute(select(GestaoEmpresaPerfil).where(
                GestaoEmpresaPerfil.empresa == e.chave, GestaoEmpresaPerfil.perfil_id == novo_perfil.id,
                GestaoEmpresaPerfil.vigencia_inicio == hoje)).scalars().first()
            if r is None:
                r = GestaoEmpresaPerfil(empresa=e.chave, empresa_nome=e.nome, perfil_id=novo_perfil.id,
                                        vigencia_inicio=hoje, status="pendente")
                db.add(r)
            else:
                r.vigencia_fim, r.alterado_por = "", usuario
    db.commit()
