"""Regras da Central de Acesso.

- Administrador: papel do SSO em ACESSO_PAPEIS_ADMIN ou login em ACESSO_ADMINS — acesso total,
  mesmo sem cadastro (é quem libera os outros).
- Demais: só com cadastro ATIVO. Modo «perfil» usa as permissões do perfil; modo «tela», as
  permissões próprias do usuário. Sem cadastro = sem acesso; a primeira visita fica registrada
  como pedido pendente para o administrador liberar.
- Nível «editar» inclui «ver». Uma rota exige UMA das telas listadas (services/acesso_telas.py).
"""
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models.acesso import AcessoPerfil, AcessoUsuario
from app.repositories import acesso_repository as repo
from app.schemas import SessionUser
from app.schemas_acesso import MeuAcesso, Perfil, PerfilIn, Tela, Usuario, UsuarioIn
from app.services.acesso_telas import EDITAR, IDS_TELAS, TELAS, VER

ORDEM = {VER: 1, EDITAR: 2}


class RegraAcessoError(ValueError):
    """Regra violada: 422 com a mensagem para o usuário."""


class NaoEncontrado(LookupError):
    pass


@dataclass
class Permissoes:
    admin: bool
    situacao: str
    perfil: str | None = None
    telas: dict[str, str] = field(default_factory=dict)

    def pode(self, telas: tuple[str, ...], nivel: str) -> bool:
        if not telas:
            return True
        return any(ORDEM.get(self.telas.get(t, ""), 0) >= ORDEM[nivel] for t in telas)


def _lista(texto: str) -> set[str]:
    return {x.strip().lower() for x in texto.split(",") if x.strip()}


def normalizar_login(username: str) -> str:
    return username.strip().lower()


def _json(texto: str) -> dict[str, str]:
    try:
        v = json.loads(texto or "{}")
    except ValueError:
        return {}
    return {k: x for k, x in v.items() if k in IDS_TELAS and x in ORDEM} if isinstance(v, dict) else {}


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def e_admin_sso(u: SessionUser) -> bool:
    return u.role.strip().lower() in _lista(settings.acesso_papeis_admin) or normalizar_login(u.username) in _lista(settings.acesso_admins)


def permissoes(db: Session, u: SessionUser) -> Permissoes:
    if e_admin_sso(u):
        return Permissoes(admin=True, situacao="ativo", perfil="Administrador (SSO)", telas={t: EDITAR for t in IDS_TELAS})
    reg = repo.usuario(db, normalizar_login(u.username))
    if reg is None:
        return Permissoes(admin=False, situacao="pendente")
    if reg.situacao != "ativo":
        return Permissoes(admin=False, situacao=reg.situacao)
    if reg.modo == "tela":
        return Permissoes(admin=False, situacao="ativo", perfil=None, telas=_json(reg.permissoes_json))
    p = repo.perfil(db, reg.perfil_id) if reg.perfil_id else None
    if p is not None and p.sistema:
        # Perfil de fábrica (Administrador): tudo, inclusive telas criadas depois do cadastro.
        return Permissoes(admin=False, situacao="ativo", perfil=p.nome, telas={t: EDITAR for t in IDS_TELAS})
    return Permissoes(admin=False, situacao="ativo", perfil=p.nome if p else None, telas=_json(p.permissoes_json) if p else {})


def meu_acesso(db: Session, u: SessionUser) -> MeuAcesso:
    """Permissões da sessão; registra o último acesso (e o pedido, na primeira visita)."""
    login = normalizar_login(u.username)
    reg = repo.usuario(db, login)
    agora = datetime.now(timezone.utc)
    if reg is None and not e_admin_sso(u):
        db.add(AcessoUsuario(username=login, nome=u.nome, situacao="pendente", modo="perfil", ultimo_acesso=agora,
                             alterado_por="(primeiro acesso)"))
    elif reg is not None:
        reg.ultimo_acesso = agora
        if not reg.nome:
            reg.nome = u.nome
    db.commit()
    p = permissoes(db, u)
    return MeuAcesso(username=login, nome=u.nome, admin=p.admin, situacao=p.situacao,
                     perfil=p.perfil, permissoes=p.telas)


def telas() -> list[Tela]:
    return [Tela(id=i, nome=n, grupo=g) for i, n, g in TELAS]


# ------------------------------------------------------------------- perfis ----
def _perfil_out(p: AcessoPerfil, usos: dict[int, int]) -> Perfil:
    return Perfil(id=p.id, nome=p.nome, descricao=p.descricao, permissoes=_json(p.permissoes_json),
                  sistema=p.sistema, usuarios=usos.get(p.id, 0), alteradoEm=_iso(p.alterado_em), alteradoPor=p.alterado_por)


def listar_perfis(db: Session) -> list[Perfil]:
    usos = repo.usuarios_por_perfil(db)
    return [_perfil_out(p, usos) for p in repo.perfis(db)]


def _nome_livre(db: Session, nome: str, pid: int | None) -> None:
    outro = repo.perfil_por_nome(db, nome)
    if outro is not None and outro.id != pid:
        raise RegraAcessoError(f"Já existe o perfil «{outro.nome}».")


def criar_perfil(db: Session, body: PerfilIn, usuario: str) -> list[Perfil]:
    _nome_livre(db, body.nome, None)
    db.add(AcessoPerfil(nome=body.nome, descricao=body.descricao, permissoes_json=json.dumps(body.permissoes), alterado_por=usuario))
    db.commit()
    return listar_perfis(db)


def alterar_perfil(db: Session, pid: int, body: PerfilIn, usuario: str) -> list[Perfil]:
    p = repo.perfil(db, pid)
    if p is None:
        raise NaoEncontrado(f"Perfil {pid} não encontrado.")
    _nome_livre(db, body.nome, pid)
    perms = dict(body.permissoes)
    if p.sistema:
        # O perfil de fábrica nunca perde a Central de Acesso (senão ninguém mais libera nada).
        perms["acesso"] = EDITAR
    p.nome, p.descricao, p.permissoes_json, p.alterado_por = body.nome, body.descricao, json.dumps(perms), usuario
    db.commit()
    return listar_perfis(db)


def excluir_perfil(db: Session, pid: int) -> list[Perfil]:
    p = repo.perfil(db, pid)
    if p is None:
        raise NaoEncontrado(f"Perfil {pid} não encontrado.")
    if p.sistema:
        raise RegraAcessoError(f"O perfil «{p.nome}» é de fábrica e não pode ser excluído.")
    n = repo.usuarios_por_perfil(db).get(pid, 0)
    if n:
        raise RegraAcessoError(f"O perfil «{p.nome}» está em uso por {n} usuário(s); troque o perfil deles antes.")
    db.delete(p)
    db.commit()
    return listar_perfis(db)


# ------------------------------------------------------------------ usuários ----
def _usuario_out(u: AcessoUsuario, nomes: dict[int, str]) -> Usuario:
    return Usuario(username=u.username, nome=u.nome, email=u.email, situacao=u.situacao, modo=u.modo,
                   perfilId=u.perfil_id, perfil=nomes.get(u.perfil_id) if u.perfil_id else None,
                   permissoes=_json(u.permissoes_json), ultimoAcesso=_iso(u.ultimo_acesso),
                   alteradoEm=_iso(u.alterado_em), alteradoPor=u.alterado_por)


def listar_usuarios(db: Session) -> list[Usuario]:
    nomes = {p.id: p.nome for p in repo.perfis(db)}
    return [_usuario_out(u, nomes) for u in repo.usuarios(db)]


def gravar_usuario(db: Session, username: str, body: UsuarioIn, usuario: str) -> list[Usuario]:
    login = normalizar_login(username)
    if not login:
        raise RegraAcessoError("Informe o login do usuário (o mesmo do SSO).")
    if body.modo == "perfil":
        if body.perfilId is None or repo.perfil(db, body.perfilId) is None:
            raise RegraAcessoError("Escolha um perfil para o acesso por perfil.")
    reg = repo.usuario(db, login)
    if reg is None:
        reg = AcessoUsuario(username=login)
        db.add(reg)
    reg.nome, reg.email, reg.situacao, reg.modo = body.nome, body.email, body.situacao, body.modo
    reg.perfil_id = body.perfilId if body.modo == "perfil" else None
    reg.permissoes_json = json.dumps(body.permissoes if body.modo == "tela" else {})
    reg.alterado_por = usuario
    db.commit()
    return listar_usuarios(db)


def excluir_usuario(db: Session, username: str) -> list[Usuario]:
    reg = repo.usuario(db, normalizar_login(username))
    if reg is None:
        raise NaoEncontrado(f"Usuário {username} não encontrado.")
    db.delete(reg)
    db.commit()
    return listar_usuarios(db)
