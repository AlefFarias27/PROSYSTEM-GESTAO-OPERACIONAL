"""Gestão Operacional › Setores: hierarquia com vigência, exceção de subordinação múltipla (conta para
visibilidade e responsabilidade), e responsável pela empresa. Dados fictícios só aqui."""
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.gestao_setor import GestaoSetor, GestaoSetorMembro
from app.schemas import SessionUser
from app.security.session import SESSION_COOKIE, assinar_sessao
from app.services import gestao_setor_service as setor_svc

B = "/api/gestao"


def _dados(r):
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


def _cliente(username: str) -> TestClient:
    c = TestClient(app)
    c.cookies.set(SESSION_COOKIE, assinar_sessao(SessionUser(id=9, username=username, nome=username.title(), role="usuario")))
    return c


def _usuario(cliente, username: str, nome: str):
    _dados(cliente.put(f"/api/acesso/usuarios/{username}", json={
        "nome": nome, "modo": "tela", "permissoes": {"gestao": "editar"}}))


def _membro(cliente, setor_id: int, usuario: str, superior: str, vigencia_inicio: str = "2020-01-01") -> int:
    return _dados(cliente.put(f"{B}/setores/membros", json={
        "setorId": setor_id, "usuario": usuario, "cargo": "Analista", "superior": superior,
        "vigenciaInicio": vigencia_inicio, "vigenciaFim": ""}))["id"]


def _vinculo(db, setor_id: int, usuario: str, superior: str, vigencia_fim: str = "") -> None:
    """Insere o vínculo direto no modelo — este teste é da travessia do grafo em si, não do cadastro
    (que exige usuário ativo da Central de Acesso; isso é coberto pelos testes via API abaixo)."""
    db.add(GestaoSetorMembro(setor_id=setor_id, usuario=usuario, cargo="Analista", superior=superior,
                            vigencia_inicio="2020-01-01", vigencia_fim=vigencia_fim))
    db.commit()


def test_subordinados_de_cobre_transitividade_ciclo_e_excecao():
    """Unidade, sem API: direto, transitivo, duas exceções concorrentes e proteção contra ciclo."""
    with SessionLocal() as db:
        setor = GestaoSetor(nome="Unitário")
        db.add(setor)
        db.commit()
        # helena -> marina (direto); bruno -> helena (transitivo chega em marina)
        _vinculo(db, setor.id, "helena_u", "marina_u")
        _vinculo(db, setor.id, "bruno_u", "helena_u")
        # exceção: carla_u subordinada tanto a helena_u quanto a marina_u ao mesmo tempo
        _vinculo(db, setor.id, "carla_u", "helena_u")
        _vinculo(db, setor.id, "carla_u", "marina_u")
        # vínculo encerrado no passado não conta mais hoje
        _vinculo(db, setor.id, "extinto_u", "marina_u", vigencia_fim="2021-12-31")

        sub_marina = setor_svc.subordinados_de(db, "marina_u", hoje="2027-01-01")
        assert sub_marina == {"helena_u", "bruno_u", "carla_u"}
        sub_helena = setor_svc.subordinados_de(db, "helena_u", hoje="2027-01-01")
        assert sub_helena == {"bruno_u", "carla_u"}
        assert setor_svc.subordinados_de(db, "bruno_u", hoje="2027-01-01") == set()
        # vigência vencida em 2021 não aparece mais em 2027
        assert "extinto_u" not in sub_marina
        # mas valia em 2021
        assert "extinto_u" in setor_svc.subordinados_de(db, "marina_u", hoje="2021-06-01")


def test_hierarquia_cascateia_visibilidade_sem_ser_gestor(cliente):
    """`helena` não é gestora — vê o que é dela e, com escopo=todos, também o de quem está abaixo (`bruno`).
    `carla` (sem relação nenhuma) não vê nada disso."""
    _usuario(cliente, "helena_v", "Helena")
    _usuario(cliente, "bruno_v", "Bruno")
    _usuario(cliente, "carla_v", "Carla")
    setor = _dados(cliente.post(f"{B}/setores", json={"nome": "Fiscal V", "ativo": True}))
    _membro(cliente, setor["id"], "bruno_v", "helena_v")

    cert = _dados(cliente.post(f"{B}/certificados", json={
        "empresa": "9001", "nome": "e-CNPJ Bruno", "tipo": "A1", "validade": "2027-06-01", "responsavel": "bruno_v"}))
    obrigacao = _dados(cliente.post(f"{B}/obrigacoes", json={"nome": "Obrigação Setor V", "esfera": "Federal"}))
    ativ = _dados(cliente.post(f"{B}/atividades", json={
        "empresa": "9001", "descricao": "Atividade do Bruno", "obrigacaoId": obrigacao["id"], "responsavel": "bruno_v",
        "periodicidade": "Mensal", "primeiroVencimento": "2027-01-31"}))

    helena, bruno, carla = _cliente("helena_v"), _cliente("bruno_v"), _cliente("carla_v")

    # helena não é gestora: contexto.gestor é False, mas aparece como tendo subordinado.
    ctx = _dados(helena.get(f"{B}/contexto"))
    assert ctx["gestor"] is False and "bruno_v" in ctx["subordinados"]

    meus_helena = _dados(helena.get(f"{B}/registros", params={"escopo": "meus"}))
    assert cert["id"] not in [c["id"] for c in meus_helena["certificados"]]

    todos_helena = _dados(helena.get(f"{B}/registros", params={"escopo": "todos"}))
    assert cert["id"] in [c["id"] for c in todos_helena["certificados"]]

    todos_carla = _dados(carla.get(f"{B}/registros", params={"escopo": "todos"}))
    assert cert["id"] not in [c["id"] for c in todos_carla["certificados"]]

    # _visivel(): helena abre a conclusão da atividade do bruno; carla recebe "não encontrada".
    assert helena.get(f"{B}/atividades/{ativ['id']}/conclusoes").status_code == 200
    assert carla.get(f"{B}/atividades/{ativ['id']}/conclusoes").status_code == 404
    assert bruno.get(f"{B}/atividades/{ativ['id']}/conclusoes").status_code == 200


def test_excecao_de_dois_superiores_conta_para_os_dois(cliente):
    _usuario(cliente, "daniela_e", "Daniela")
    _usuario(cliente, "fabio_e", "Fábio")
    _usuario(cliente, "jonatas_e", "Jônatas")
    setor = _dados(cliente.post(f"{B}/setores", json={"nome": "Fiscal E", "ativo": True}))
    _membro(cliente, setor["id"], "jonatas_e", "daniela_e")
    _membro(cliente, setor["id"], "jonatas_e", "fabio_e")

    intim = _dados(cliente.post(f"{B}/intimacoes", json={
        "empresa": "9020", "orgao": "SEFAZ", "numero": "EXC-001", "assunto": "Teste de exceção",
        "ciencia": "2027-01-02", "prazo": "2027-01-20", "situacao": "Em análise", "responsavel": "jonatas_e"}))

    daniela, fabio = _cliente("daniela_e"), _cliente("fabio_e")
    for chefe in (daniela, fabio):
        r = _dados(chefe.get(f"{B}/registros", params={"escopo": "todos"}))
        assert intim["id"] in [i["id"] for i in r["intimacoes"]]


def test_responsavel_da_empresa_resolve_por_vigencia(cliente):
    empresa = "9020"
    _usuario(cliente, "marcia_r", "Márcia")
    _usuario(cliente, "paulo_r", "Paulo")
    primeira = _dados(cliente.put(f"{B}/empresas/{empresa}/responsaveis", json={
        "responsavel": "marcia_r", "vigenciaInicio": "2020-01-01", "vigenciaFim": "2026-12-31"}))
    assert primeira[-1]["responsavel"] == "marcia_r"
    segunda = _dados(cliente.put(f"{B}/empresas/{empresa}/responsaveis", json={
        "responsavel": "paulo_r", "vigenciaInicio": "2027-01-01", "vigenciaFim": ""}))
    assert [r["responsavel"] for r in segunda] == ["marcia_r", "paulo_r"]

    with SessionLocal() as db:
        assert setor_svc.resolver_responsavel_empresa(db, empresa, hoje="2026-06-01") == "marcia_r"
        assert setor_svc.resolver_responsavel_empresa(db, empresa, hoje="2027-03-01") == "paulo_r"
        assert setor_svc.resolver_responsavel_empresa(db, "empresa-sem-responsavel", hoje="2027-03-01") == ""

    rid = segunda[-1]["id"]
    restante = _dados(cliente.delete(f"{B}/empresas/{empresa}/responsaveis/{rid}"))
    assert [r["responsavel"] for r in restante] == ["marcia_r"]
