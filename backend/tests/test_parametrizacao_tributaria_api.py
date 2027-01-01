"""Parametrização Tributária por Empresa e Exercício (MIT): cadastro de regime por empresa/ano (histórico por
vigência, nunca edita exercício encerrado), catálogo global de código de receita esperado (checagem
secundária) e exceção pontual por empresa — CRUD via API + `resolver_parametrizacao_vigente` nunca caindo
para outro ano (cobertura de cada operação do motor que usa esses dados fica em
`test_motor_validacao_unitario.py`).
"""
from app.database import SessionLocal
from app.services import gestao_tributario_service as svc

B = "/api/gestao"


def _dados(r):
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


def test_cria_e_lista_parametrizacao(cliente):
    dados = _dados(cliente.put(f"{B}/empresas/9500/parametrizacao-tributaria", json={
        "anoCalendario": 2026, "tributacaoLucro": "2", "enquadramentoLucroReal": "",
        "regimePisCofins": "1", "vigenciaInicio": "2026-01", "vigenciaFim": "", "observacoes": "",
    }))
    assert len(dados) == 1
    assert dados[0]["tributacaoLucro"] == "2" and dados[0]["regimePisCofins"] == "1"
    assert dados[0]["vigenciaFim"] == ""


def test_editar_exercicio_encerrado_bloqueia_mas_nova_vigencia_e_permitida(cliente):
    cliente.put(f"{B}/empresas/9501/parametrizacao-tributaria", json={
        "anoCalendario": 2025, "tributacaoLucro": "3", "enquadramentoLucroReal": "",
        "regimePisCofins": "2", "vigenciaInicio": "2025-01", "vigenciaFim": "2025-12", "observacoes": "",
    })
    bloqueado = cliente.put(f"{B}/empresas/9501/parametrizacao-tributaria", json={
        "anoCalendario": 2025, "tributacaoLucro": "1", "enquadramentoLucroReal": "obrigatorio",
        "regimePisCofins": "1", "vigenciaInicio": "2025-01", "vigenciaFim": "", "observacoes": "",
    })
    assert bloqueado.status_code == 422 and "encerrada" in bloqueado.json()["detail"].lower()

    dados = _dados(cliente.put(f"{B}/empresas/9501/parametrizacao-tributaria", json={
        "anoCalendario": 2025, "tributacaoLucro": "1", "enquadramentoLucroReal": "obrigatorio",
        "regimePisCofins": "1", "vigenciaInicio": "2025-06", "vigenciaFim": "", "observacoes": "",
    }))
    assert len(dados) == 2


def test_resolver_parametrizacao_vigente_nunca_cai_para_outro_ano(cliente):
    cliente.put(f"{B}/empresas/9502/parametrizacao-tributaria", json={
        "anoCalendario": 2025, "tributacaoLucro": "3", "enquadramentoLucroReal": "",
        "regimePisCofins": "2", "vigenciaInicio": "2025-01", "vigenciaFim": "", "observacoes": "",
    })
    with SessionLocal() as db:
        vigente = svc.resolver_parametrizacao_vigente(db, "9502", "2025-06")
        assert vigente is not None and vigente.tributacao_lucro == "3"
        assert svc.resolver_parametrizacao_vigente(db, "9502", "2026-01") is None
        assert svc.resolver_parametrizacao_vigente(db, "9502", "2024-12") is None


def test_exclui_parametrizacao(cliente):
    criada = _dados(cliente.put(f"{B}/empresas/9504/parametrizacao-tributaria", json={
        "anoCalendario": 2026, "tributacaoLucro": "7", "enquadramentoLucroReal": "",
        "regimePisCofins": "4", "vigenciaInicio": "2026-01", "vigenciaFim": "", "observacoes": "",
    }))
    rid = criada[0]["id"]
    restante = _dados(cliente.delete(f"{B}/empresas/9504/parametrizacao-tributaria/{rid}"))
    assert restante == []


def test_catalogo_codigos_receita_cria_e_edita(cliente):
    lista = _dados(cliente.put(f"{B}/codigos-receita/0", json={
        "tributo": "IRPJ", "tributacaoLucro": "3", "enquadramentoLucroReal": "", "momentoApuracao": "",
        "regimePisCofins": "", "codigo": "2089-teste", "vigenciaInicio": "2025-01", "vigenciaFim": "", "ativo": True,
    }))
    rid = next(c["id"] for c in lista if c["codigo"] == "2089-teste")

    editado = _dados(cliente.put(f"{B}/codigos-receita/{rid}", json={
        "tributo": "IRPJ", "tributacaoLucro": "3", "enquadramentoLucroReal": "", "momentoApuracao": "",
        "regimePisCofins": "", "codigo": "2089-editado", "vigenciaInicio": "2025-01", "vigenciaFim": "", "ativo": True,
    }))
    assert next(c for c in editado if c["id"] == rid)["codigo"] == "2089-editado"

    restante = _dados(cliente.delete(f"{B}/codigos-receita/{rid}"))
    assert all(c["id"] != rid for c in restante)


def test_excecao_codigo_receita_por_empresa(cliente):
    dados = _dados(cliente.put(f"{B}/empresas/9503/codigo-receita-excecoes", json={
        "tributo": "PIS", "codigo": "691299", "vigenciaInicio": "", "vigenciaFim": "",
        "motivo": "Acordo específico homologado com a Receita",
    }))
    assert dados[0]["codigo"] == "691299" and dados[0]["motivo"]

    rid = dados[0]["id"]
    restante = _dados(cliente.delete(f"{B}/empresas/9503/codigo-receita-excecoes/{rid}"))
    assert restante == []
