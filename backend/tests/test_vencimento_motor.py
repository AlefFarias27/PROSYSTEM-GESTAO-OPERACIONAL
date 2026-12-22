"""Motor de vencimento (catálogo de atividades, Fase 1 do Planejamento) — só função pura, sem banco. Casos de
«Exemplos de teste» da especificação funcional (seção 8.6) mais os demais tipos de regra e políticas de ajuste
de dia não útil."""
from datetime import date

import pytest

from app.services import vencimento_service as v


# ---------------------------------------------------------------- dia fixo + ajuste de dia não útil ----
def test_dia_fixo_domingo_antecipa_postega_ou_mantem():
    regra_ante = v.DiaFixoMes(dia=15, ajuste="antecipar")
    regra_poste = v.DiaFixoMes(dia=15, ajuste="postergar")
    regra_mant = v.DiaFixoMes(dia=15, ajuste="manter")
    kw = dict(mes_referencia="2027-08", inicio_competencia=date(2027, 8, 1), fim_competencia=date(2027, 8, 31), nao_uteis=set())
    assert v.resolver_regra(regra_ante, **kw) == date(2027, 8, 13)   # 15/08/2027 é domingo
    assert v.resolver_regra(regra_poste, **kw) == date(2027, 8, 16)
    assert v.resolver_regra(regra_mant, **kw) == date(2027, 8, 15)


def test_dia_fixo_inexistente_usa_ultimo_dia_do_mes_ou_bloqueia():
    kw = dict(mes_referencia="2028-02", inicio_competencia=date(2028, 2, 1), fim_competencia=date(2028, 2, 29), nao_uteis=set())
    assert v.resolver_regra(v.DiaFixoMes(dia=31, dia_inexistente="ultimo_dia_mes"), **kw) == date(2028, 2, 29)  # bissexto
    with pytest.raises(v.RegraInvalida):
        v.resolver_regra(v.DiaFixoMes(dia=31, dia_inexistente="bloquear"), **kw)


def test_dia_fixo_ano_nao_bissexto():
    kw = dict(mes_referencia="2027-02", inicio_competencia=date(2027, 2, 1), fim_competencia=date(2027, 2, 28), nao_uteis=set())
    assert v.resolver_regra(v.DiaFixoMes(dia=31), **kw) == date(2027, 2, 28)


# ---------------------------------------------------------------- Nº dia útil do mês ----
def test_ultimo_dia_util_do_mes():
    kw = dict(mes_referencia="2027-08", inicio_competencia=date(2027, 8, 1), fim_competencia=date(2027, 8, 31), nao_uteis=set())
    assert v.resolver_regra(v.DiaUtilMes(n=1, a_partir_do="fim"), **kw) == date(2027, 8, 31)  # 31/08/2027 é terça


def test_quinto_dia_util_de_dezembro():
    kw = dict(mes_referencia="2026-12", inicio_competencia=date(2026, 12, 1), fim_competencia=date(2026, 12, 31), nao_uteis=set())
    assert v.resolver_regra(v.DiaUtilMes(n=5, a_partir_do="inicio"), **kw) == date(2026, 12, 7)


def test_dia_util_do_mes_considera_feriado_cadastrado():
    kw = dict(mes_referencia="2026-11", inicio_competencia=date(2026, 11, 1), fim_competencia=date(2026, 11, 30),
              nao_uteis={"2026-11-02"})
    assert v.resolver_regra(v.DiaUtilMes(n=1, a_partir_do="inicio"), **kw) == date(2026, 11, 3)  # 01/11 domingo, 02/11 feriado


def test_n_dias_uteis_alem_do_mes_e_configuracao_invalida():
    kw = dict(mes_referencia="2026-02", inicio_competencia=date(2026, 2, 1), fim_competencia=date(2026, 2, 28), nao_uteis=set())
    with pytest.raises(v.RegraInvalida):
        v.resolver_regra(v.DiaUtilMes(n=99, a_partir_do="fim"), **kw)


# ---------------------------------------------------------------- dia da semana + Nª ocorrência ----
def test_dia_da_semana_na_enesima_ocorrencia_e_na_ultima():
    kw = dict(mes_referencia="2026-11", inicio_competencia=date(2026, 11, 1), fim_competencia=date(2026, 11, 30), nao_uteis=set())
    # novembro/2026: segundas-feiras em 02, 09, 16, 23, 30
    assert v.resolver_regra(v.DiaSemanaOcorrencia(dia_semana=0, ocorrencia=2), **kw) == date(2026, 11, 9)
    assert v.resolver_regra(v.DiaSemanaOcorrencia(dia_semana=0, ocorrencia=-1), **kw) == date(2026, 11, 30)


def test_ocorrencia_de_dia_da_semana_alem_do_mes_e_invalida():
    kw = dict(mes_referencia="2026-11", inicio_competencia=date(2026, 11, 1), fim_competencia=date(2026, 11, 30), nao_uteis=set())
    with pytest.raises(v.RegraInvalida):
        v.resolver_regra(v.DiaSemanaOcorrencia(dia_semana=0, ocorrencia=6), **kw)


# ---------------------------------------------------------------- offset de dias ----
def test_offset_dias_corridos_antes_do_fim_da_competencia_com_ajuste():
    kw = dict(mes_referencia="2026-11", inicio_competencia=date(2026, 11, 1), fim_competencia=date(2026, 11, 30), nao_uteis=set())
    regra = v.OffsetDias(quantidade=1, unidade="corridos", direcao="depois", referencia="fim_competencia", ajuste="postergar")
    assert v.resolver_regra(regra, **kw) == date(2026, 12, 1)  # 30/11/2026 + 1 dia corrido = 01/12 (terça, já útil)


def test_offset_dias_uteis_antes_do_inicio_da_competencia():
    kw = dict(mes_referencia="2026-11", inicio_competencia=date(2026, 11, 2), fim_competencia=date(2026, 11, 30), nao_uteis=set())
    # 02/11/2026 é segunda; 2 dias úteis antes = sexta 30/10 e quinta 29/10
    regra = v.OffsetDias(quantidade=2, unidade="uteis", direcao="antes", referencia="inicio_competencia")
    assert v.resolver_regra(regra, **kw) == date(2026, 10, 29)


# ---------------------------------------------------------------- derivado do prazo legal ----
def test_prazo_interno_derivado_do_legal_em_dias_uteis():
    kw = dict(mes_referencia="2027-08", inicio_competencia=date(2027, 8, 1), fim_competencia=date(2027, 8, 31), nao_uteis=set())
    regra = v.DerivadoDoLegal(quantidade=2, unidade="uteis")
    assert v.resolver_regra(regra, prazo_legal=date(2027, 8, 20), **kw) == date(2027, 8, 18)  # legal é sexta


def test_prazo_interno_igual_ao_legal():
    kw = dict(mes_referencia="2027-08", inicio_competencia=date(2027, 8, 1), fim_competencia=date(2027, 8, 31), nao_uteis=set())
    assert v.resolver_regra(v.DerivadoDoLegal(quantidade=0), prazo_legal=date(2027, 8, 20), **kw) == date(2027, 8, 20)


def test_derivado_do_legal_sem_prazo_legal_calculado_e_invalido():
    kw = dict(mes_referencia="2027-08", inicio_competencia=date(2027, 8, 1), fim_competencia=date(2027, 8, 31), nao_uteis=set())
    with pytest.raises(v.RegraInvalida):
        v.resolver_regra(v.DerivadoDoLegal(quantidade=0), prazo_legal=None, **kw)


# ---------------------------------------------------------------- deslocamento de mês ----
def test_mes_deslocado():
    assert v.mes_deslocado("2026-11", 0) == "2026-11"
    assert v.mes_deslocado("2026-11", 1) == "2026-12"
    assert v.mes_deslocado("2026-12", 1) == "2027-01"
    assert v.mes_deslocado("2026-12", 2) == "2027-02"


# ---------------------------------------------------------------- ordem fixa (seção 8.5) ----
def test_resolver_ocorrencia_deriva_interno_do_legal_ja_calculado():
    resultado = v.resolver_ocorrencia(
        competencia="2027-07",
        deslocamento_mes_legal=1, deslocamento_mes_interno=1,
        regra_legal=v.DiaFixoMes(dia=20),
        regra_interna=v.DerivadoDoLegal(quantidade=2, unidade="uteis"),
        nao_uteis_legal_por_mes=lambda _m: set(),
        nao_uteis_interno_por_mes=lambda _m: set(),
    )
    assert resultado.prazo_legal_efetivo == date(2027, 8, 20)
    assert resultado.prazo_interno_efetivo == date(2027, 8, 18)


def test_resolver_ocorrencia_sem_prazo_legal_explicito():
    resultado = v.resolver_ocorrencia(
        competencia="2026-11",
        deslocamento_mes_legal=0, deslocamento_mes_interno=1,
        regra_legal=v.SemPrazo(),
        regra_interna=v.DiaUtilMes(n=5, a_partir_do="inicio"),
        nao_uteis_legal_por_mes=lambda _m: set(),
        nao_uteis_interno_por_mes=lambda _m: set(),
    )
    assert resultado.prazo_legal_efetivo is None
    assert resultado.prazo_interno_efetivo == date(2026, 12, 7)  # 5º dia útil de dezembro/2026
