"""Leitura do Focco (FOCCO3I), somente SELECT: empresas, plano de contas e as empresas de cada conta.

Plano: TCTA_CTAB — códigos de 1, 2, 4, 6 e 10 dígitos (níveis 1 a 5); o reduzido (COD_RED) existe nas
analíticas. Conta encerrada = DT_FINAL anterior a hoje (vigente = 2999-12-31). As mesmas consultas do
ProSystem · Contabilidade (relatório de balancete e cadastros do Focco).
"""
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import Connection, bindparam, text


def _dec(v: Any) -> Decimal:
    return Decimal(str(v)) if v is not None else Decimal("0")

# Empresas que têm plano de contas (as de fora não fecham balancete).
SQL_EMPRESAS = text("""
SELECT T.ID, T.RAZAO_SOCIAL, T.CNPJ
  FROM FOCCO3I.TEMPRESAS T
 WHERE EXISTS (SELECT 1 FROM FOCCO3I.TEMP_CTA_CTAB E WHERE E.EMPR_ID = T.ID)
 ORDER BY T.ID
""")

SQL_PLANO = text("""
SELECT C.CTA, C.DESCRICAO, C.COD_RED,
       CASE WHEN C.DT_FINAL IS NOT NULL AND C.DT_FINAL < TRUNC(SYSDATE) THEN 0 ELSE 1 END AS ATIVA
  FROM FOCCO3I.TCTA_CTAB C
 ORDER BY C.CTA
""")

# Empresas em que cada conta analítica está cadastrada, com a descrição e o reduzido dela ali.
SQL_EMPRESAS_DAS_CONTAS = text("""
SELECT C.CTA, E.EMPR_ID, E.DESCRICAO, E.COD_RED
  FROM FOCCO3I.TEMP_CTA_CTAB E
  JOIN FOCCO3I.TCTA_CTAB C ON C.ID = E.CTA_CTAB_ID
 WHERE LENGTH(C.CTA) = 10
 ORDER BY C.CTA, E.EMPR_ID
""")


def empresas(conn: Connection) -> list[tuple[int, str, str]]:
    return [(int(i), str(r or "").strip(), str(c or "").strip()) for i, r, c in conn.execute(SQL_EMPRESAS)]


def plano(conn: Connection) -> list[tuple[Any, ...]]:
    return [tuple(r) for r in conn.execute(SQL_PLANO)]


def empresas_das_contas(conn: Connection) -> list[tuple[Any, ...]]:
    return [tuple(r) for r in conn.execute(SQL_EMPRESAS_DAS_CONTAS)]


# Livro de Apuração do ICMS (equivalente ao FFIS0304/RFIS0304) resumido a um estabelecimento × mês: as
# linhas 01 (débito), 05 (crédito), 09 (saldo credor anterior), 02/03/06/07/12 (ajustes do fiscal) do
# demonstrativo oficial — o suficiente para recalcular 11 (saldo devedor), 13 (a recolher) e 14 (saldo
# credor a transportar) em Python. Fórmula validada célula a célula contra o RFIS0304 real (ver
# QUERY/FISCAL/CONFERENCIA_ICMS no db_consulta): TP_ICMS='T' do tipo de nota decide o que gera imposto;
# saída filtra por DT_EMIS/DT_CANC + série e tipo de nota no livro (LIS_REG_SAIDA); entrada por DT_ENT +
# CANCELADA, e soma também o ICMS de frete/despesa do item ao crédito.
SQL_APURACAO_ICMS = text("""
SELECT
  (SELECT NVL(SUM(NVL(I.VLR_ICMS,0)),0)
     FROM FOCCO3I.TITENS_NFS I
     JOIN FOCCO3I.TNFS_SAIDA N ON N.ID = I.NFS_ID
     JOIN FOCCO3I.TTIPOS_NF TT ON TT.ID = I.TPNF_ID
     JOIN FOCCO3I.TSERIES_NF SR ON SR.ID = N.SRNF_ID
    WHERE N.EMPR_ID = :empr_id AND N.DT_EMIS BETWEEN :dt_ini AND :dt_fim AND N.DT_CANC IS NULL
      AND SR.LIS_REG_SAIDA = 1 AND TT.LIS_REG_SAIDA = 1 AND TT.TP_ICMS = 'T') AS L1,
  (SELECT NVL(SUM(NVL(I.VLR_ICMS,0) + NVL(I.VLR_ICMS_FRETE,0) + NVL(I.VLR_ICMS_DESP,0)),0)
     FROM FOCCO3I.TITENS_NFE I
     JOIN FOCCO3I.TNFS_ENTRADA N ON N.ID = I.NFE_ID
     JOIN FOCCO3I.TTIPOS_NF_ENT TP ON TP.ID = I.TTP_NF_ENT_ID
    WHERE N.EMPR_ID = :empr_id AND N.DT_ENT BETWEEN :dt_ini AND :dt_fim AND NVL(N.CANCELADA,0) = 0
      AND TP.TP_ICMS = 'T') AS L5,
  (SELECT NVL(SUM(NVL(PA.SDO_CREDOR,0)),0)
     FROM FOCCO3I.TPER_APU_ICMS PA
    WHERE PA.EMPR_ID = :empr_id
      AND TRUNC(TO_DATE(SUBSTR(PA.PERIODO,1,10),'DD/MM/YYYY'),'MM') = TRUNC(:dt_ini,'MM')) AS L9,
  (SELECT NVL(SUM(CASE WHEN L.NATUREZA_LINHA = 'OD' THEN R.VALOR ELSE 0 END),0)
     FROM FOCCO3I.TLCTO_RES_ICMS R
     JOIN FOCCO3I.TPER_APU_ICMS PA ON PA.ID = R.PER_ICMS_ID
     JOIN FOCCO3I.TLIN_APU_ICMS L ON L.ID = R.L_APU_ICMS_ID
    WHERE PA.EMPR_ID = :empr_id
      AND TRUNC(TO_DATE(SUBSTR(PA.PERIODO,1,10),'DD/MM/YYYY'),'MM') = TRUNC(:dt_ini,'MM')) AS L2,
  (SELECT NVL(SUM(CASE WHEN L.NATUREZA_LINHA = 'EC' THEN R.VALOR ELSE 0 END),0)
     FROM FOCCO3I.TLCTO_RES_ICMS R
     JOIN FOCCO3I.TPER_APU_ICMS PA ON PA.ID = R.PER_ICMS_ID
     JOIN FOCCO3I.TLIN_APU_ICMS L ON L.ID = R.L_APU_ICMS_ID
    WHERE PA.EMPR_ID = :empr_id
      AND TRUNC(TO_DATE(SUBSTR(PA.PERIODO,1,10),'DD/MM/YYYY'),'MM') = TRUNC(:dt_ini,'MM')) AS L3,
  (SELECT NVL(SUM(CASE WHEN L.NATUREZA_LINHA = 'OC' THEN R.VALOR ELSE 0 END),0)
     FROM FOCCO3I.TLCTO_RES_ICMS R
     JOIN FOCCO3I.TPER_APU_ICMS PA ON PA.ID = R.PER_ICMS_ID
     JOIN FOCCO3I.TLIN_APU_ICMS L ON L.ID = R.L_APU_ICMS_ID
    WHERE PA.EMPR_ID = :empr_id
      AND TRUNC(TO_DATE(SUBSTR(PA.PERIODO,1,10),'DD/MM/YYYY'),'MM') = TRUNC(:dt_ini,'MM')) AS L6,
  (SELECT NVL(SUM(CASE WHEN L.NATUREZA_LINHA = 'ED' THEN R.VALOR ELSE 0 END),0)
     FROM FOCCO3I.TLCTO_RES_ICMS R
     JOIN FOCCO3I.TPER_APU_ICMS PA ON PA.ID = R.PER_ICMS_ID
     JOIN FOCCO3I.TLIN_APU_ICMS L ON L.ID = R.L_APU_ICMS_ID
    WHERE PA.EMPR_ID = :empr_id
      AND TRUNC(TO_DATE(SUBSTR(PA.PERIODO,1,10),'DD/MM/YYYY'),'MM') = TRUNC(:dt_ini,'MM')) AS L7,
  (SELECT NVL(SUM(CASE WHEN L.CODIGO = 12 THEN R.VALOR ELSE 0 END),0)
     FROM FOCCO3I.TLCTO_RES_ICMS R
     JOIN FOCCO3I.TPER_APU_ICMS PA ON PA.ID = R.PER_ICMS_ID
     JOIN FOCCO3I.TLIN_APU_ICMS L ON L.ID = R.L_APU_ICMS_ID
    WHERE PA.EMPR_ID = :empr_id
      AND TRUNC(TO_DATE(SUBSTR(PA.PERIODO,1,10),'DD/MM/YYYY'),'MM') = TRUNC(:dt_ini,'MM')) AS L12
FROM DUAL
""")


def apuracao_icms(conn: Connection, empr_id: int, dt_ini: date, dt_fim: date) -> dict[str, Decimal]:
    """Linhas 01/05/09/02/03/06/07/12 do livro de apuração do ICMS de um estabelecimento (`EMPR_ID` do
    Focco) num mês fechado (`dt_ini`..`dt_fim` = 1o ao último dia). Quem monta 11/13/14 a partir daqui é
    `focco_service.apuracao_icms_mensal`. `Decimal` (não `float`): quem soma/subtrai essas linhas precisa de
    aritmética exata, sem ruído de ponto flutuante acumulado."""
    r = conn.execute(SQL_APURACAO_ICMS, {"empr_id": empr_id, "dt_ini": dt_ini, "dt_fim": dt_fim}).first()
    campos = ("L1", "L5", "L9", "L2", "L3", "L6", "L7", "L12")
    return {c: _dec(v) for c, v in zip(campos, r)}


# Livro de Apuração do IPI, mesmo raciocínio do ICMS: `TP_IPI='T'` do tipo de nota decide o que gera
# débito/crédito; `TLIN_APU_IPI.CODIGO` numera as linhas do demonstrativo oficial (1 crédito p/ entradas,
# 2/3 crédito mercado externo, 4 estorno de débitos, 5 outros créditos, 7 saldo credor do período anterior,
# 9 débito p/ saídas, 10 estorno de créditos, 11 ressarcimento de crédito, 12 outros débitos). DIFERENÇA
# DO ICMS: `TPER_APU_IPI.SDO_CREDOR` do PRÓPRIO mês já é o resultado final apurado daquele mês (não o saldo
# herdado) — por isso aqui se lê o `SDO_CREDOR` do mês ANTERIOR (`ADD_MONTHS(...,-1)`) como entrada da linha
# 07; usar o do próprio mês duplicaria o saldo credor. Validado célula a célula contra 2 recibos reais:
# Matriz 11/2026 (saldo credor R$ 453.116,55) e Filial Atacadista 10/2026 (R$ 812,05, sem ajustes).
SQL_APURACAO_IPI = text("""
SELECT
  (SELECT NVL(SUM(NVL(I.VLR_IPI,0)),0)
     FROM FOCCO3I.TITENS_NFS I
     JOIN FOCCO3I.TNFS_SAIDA N ON N.ID = I.NFS_ID
     JOIN FOCCO3I.TTIPOS_NF TT ON TT.ID = I.TPNF_ID
     JOIN FOCCO3I.TSERIES_NF SR ON SR.ID = N.SRNF_ID
    WHERE N.EMPR_ID = :empr_id AND N.DT_EMIS BETWEEN :dt_ini AND :dt_fim AND N.DT_CANC IS NULL
      AND SR.LIS_REG_SAIDA = 1 AND TT.LIS_REG_SAIDA = 1 AND TT.TP_IPI = 'T') AS L_DEBITO,
  (SELECT NVL(SUM(NVL(I.VLR_IPI,0) + NVL(I.VLR_IPI_FRETE,0) + NVL(I.VLR_IPI_DESP,0)),0)
     FROM FOCCO3I.TITENS_NFE I
     JOIN FOCCO3I.TNFS_ENTRADA N ON N.ID = I.NFE_ID
     JOIN FOCCO3I.TTIPOS_NF_ENT TP ON TP.ID = I.TTP_NF_ENT_ID
    WHERE N.EMPR_ID = :empr_id AND N.DT_ENT BETWEEN :dt_ini AND :dt_fim AND NVL(N.CANCELADA,0) = 0
      AND TP.TP_IPI = 'T') AS L_CREDITO,
  (SELECT NVL(SUM(NVL(PA.SDO_CREDOR,0)),0)
     FROM FOCCO3I.TPER_APU_IPI PA
    WHERE PA.EMPR_ID = :empr_id
      AND TRUNC(TO_DATE(SUBSTR(PA.PERIODO,1,10),'DD/MM/YYYY'),'MM') = ADD_MONTHS(TRUNC(:dt_ini,'MM'), -1)) AS L_SALDO_ANTERIOR,
  (SELECT NVL(SUM(CASE WHEN L.CODIGO IN (2,3,4,5) THEN R.VALOR ELSE 0 END),0)
     FROM FOCCO3I.TLCTO_RES_IPI R
     JOIN FOCCO3I.TPER_APU_IPI PA ON PA.ID = R.PER_IPI_ID
     JOIN FOCCO3I.TLIN_APU_IPI L ON L.ID = R.L_APU_IPI_ID
    WHERE PA.EMPR_ID = :empr_id
      AND TRUNC(TO_DATE(SUBSTR(PA.PERIODO,1,10),'DD/MM/YYYY'),'MM') = TRUNC(:dt_ini,'MM')) AS L_AJUSTE_CREDITO,
  (SELECT NVL(SUM(CASE WHEN L.CODIGO IN (10,11,12) THEN R.VALOR ELSE 0 END),0)
     FROM FOCCO3I.TLCTO_RES_IPI R
     JOIN FOCCO3I.TPER_APU_IPI PA ON PA.ID = R.PER_IPI_ID
     JOIN FOCCO3I.TLIN_APU_IPI L ON L.ID = R.L_APU_IPI_ID
    WHERE PA.EMPR_ID = :empr_id
      AND TRUNC(TO_DATE(SUBSTR(PA.PERIODO,1,10),'DD/MM/YYYY'),'MM') = TRUNC(:dt_ini,'MM')) AS L_AJUSTE_DEBITO
FROM DUAL
""")


def apuracao_ipi(conn: Connection, empr_id: int, dt_ini: date, dt_fim: date) -> dict[str, Decimal]:
    """Débito, crédito, saldo credor anterior e ajustes do fiscal do livro de apuração do IPI de um
    estabelecimento (`EMPR_ID` do Focco) num mês fechado. Quem monta o saldo credor/devedor final a partir
    daqui é `focco_service.apuracao_ipi_mensal`. `Decimal` pelo mesmo motivo de `apuracao_icms`."""
    r = conn.execute(SQL_APURACAO_IPI, {"empr_id": empr_id, "dt_ini": dt_ini, "dt_fim": dt_fim}).first()
    campos = ("debito", "credito", "saldo_anterior", "ajuste_credito", "ajuste_debito")
    return {c: _dec(v) for c, v in zip(campos, r)}


# Mesma SQL (só a coluna FATURAMENTO) do relatório Focco "Faturamento" (tela de consulta por
# empresa/período) — CFOPs (`NAT_OPER`) por categoria (produto/revenda/sucata/serviço/industrialização/
# frete), nota cancelada (`SIT_NF='C'`) fora, e a divisão de vendas 849 ("REEMBOLSO DE DESPESA") excluída —
# validado contra o relatório real (2025: R$ 289.583.644,52). Serve a `faturamento_bate_enquadramento`
# (Lucro Real obrigatório pela Lei 9.718/98 art. 14 quando a receita bruta do ano anterior passa do limite
# do Presumido).
SQL_FATURAMENTO_ANUAL = text("""
SELECT NVL(SUM(
         CASE WHEN CFOP.NAT_OPER IN ('5933','6933') THEN NVL(ITE.VLR_BRUTO,0) ELSE NVL(ITE.VLR_TOTAL,0) END
       ),0)
  FROM FOCCO3I.TNFS_SAIDA NF
  JOIN FOCCO3I.TITENS_NFS ITE ON ITE.NFS_ID = NF.ID
  JOIN FOCCO3I.TTIPOS_NF TIP ON TIP.ID = ITE.TPNF_ID
  JOIN FOCCO3I.TNATUREZAS_OPERACAO CFOP ON CFOP.ID = TIP.NAOP_ID
  LEFT JOIN FOCCO3I.TDIVISOES_VENDAS TV ON TV.ID = ITE.DIVD_ID
 WHERE NF.SIT_NF <> 'C'
   AND NF.EMPR_ID IN :empr_ids
   AND NF.DT_EMIS BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD')
   AND NVL(TV.ID,0) <> 849
   AND (
         (CFOP.NAT_OPER IN ('5101','6101','5116','6116','5118','6118','6501','5122','6122') AND TIP.DESCRICAO NOT LIKE '%SUCATA%')
      OR (CFOP.NAT_OPER IN ('5102','6102','5405') AND TIP.DESCRICAO NOT LIKE '%SUCATA%')
      OR (CFOP.NAT_OPER IN ('5101','6101') AND TIP.DESCRICAO LIKE '%SUCATA%')
      OR (CFOP.NAT_OPER IN ('5949','6949') AND TIP.DESCRICAO LIKE '%SUCATA%')
      OR (CFOP.NAT_OPER IN ('5933','6933'))
      OR (CFOP.NAT_OPER IN ('5125','6125','5124','6124'))
      OR (CFOP.NAT_OPER IN ('5352','6352') AND NVL(NF.SIT_NFE,'Z999') <> 'Z999')
       )
""").bindparams(bindparam("empr_ids", expanding=True))


def faturamento_anual(conn: Connection, empr_ids: list[int], ano: int) -> float:
    """Receita bruta de vendas (todas as `empr_ids` do grupo, pela raiz do CNPJ) no ano-calendário —
    mesma métrica do relatório oficial de Faturamento do Focco."""
    r = conn.execute(SQL_FATURAMENTO_ANUAL, {"empr_ids": empr_ids, "ini": f"{ano}-01-01", "fim": f"{ano}-12-31"}).scalar()
    return float(r or 0)


def faturamento_mensal(conn: Connection, empr_ids: list[int], ano: int, mes: int) -> float:
    """Mesma métrica de `faturamento_anual`, só que num único mês — usado para conferir a Receita Bruta
    Auferida declarada no PGDAS-D (Simples Nacional) contra o Focco."""
    fim = date(ano + (1 if mes == 12 else 0), 1 if mes == 12 else mes + 1, 1) - timedelta(days=1)
    r = conn.execute(SQL_FATURAMENTO_ANUAL, {
        "empr_ids": empr_ids, "ini": date(ano, mes, 1).isoformat(), "fim": fim.isoformat(),
    }).scalar()
    return float(r or 0)


# Réplica simplificada (só o total, sem a quebra por CFOP/descrição) do relatório oficial "Apuração PIS/COFINS"
# do Focco: cada subselect é um dos blocos do relatório (saldo anterior, entrada=crédito, saída=débito — por
# isso o *-1 —, outros documentos, retenções, imobilizado aquisição/depreciação com prorata de 30 dias,
# outros ajustes de patrimônio e ajustes de crédito/contribuição). Somando os 9 blocos: positivo = saldo
# credor a transportar (nada a recolher); negativo = valor a recolher (o módulo do saldo).
SQL_APURACAO_PIS_COFINS = text("""
SELECT
  (SELECT NVL(SUM(CASE WHEN :livro='PIS' THEN Ant.SLD_APURADO_ANT_PIS ELSE Ant.SLD_APURADO_ANT_COFINS END),0)
     FROM FOCCO3I.TSPED_CREDITOS Ant JOIN FOCCO3I.TSPED_PISCOFINS Apu ON Apu.ID = Ant.TSPED_ID
    WHERE Apu.EMPR_ID IN :empr_ids AND Apu.DT_REFERENCIA BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD'))

  + (SELECT NVL(SUM(CASE WHEN :livro='PIS' THEN Ite.VLR_PIS ELSE Ite.VLR_COFINS END),0)
       FROM FOCCO3I.TITENS_NFE Ite JOIN FOCCO3I.TNFS_ENTRADA Ent ON Ent.ID = Ite.NFE_ID
       JOIN FOCCO3I.TTIPOS_NF_ENT TpNf ON TpNf.ID = Ite.TTP_NF_ENT_ID
      WHERE Ent.EMPR_ID IN :empr_ids AND Ent.DT_ENT BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD')
        AND Ent.CANCELADA <> 1 AND TpNf.SPED_PISCOFINS = 1
        AND NVL(CASE WHEN :livro='PIS' THEN Ite.VLR_PIS ELSE Ite.VLR_COFINS END,0) <> 0)

  + (SELECT NVL(SUM(CASE WHEN :livro='PIS' THEN Ite.VLR_PIS ELSE Ite.VLR_COFINS END),0) * -1
       FROM FOCCO3I.TITENS_NFS Ite JOIN FOCCO3I.TNFS_SAIDA Sai ON Sai.ID = Ite.NFS_ID
      WHERE Sai.EMPR_ID IN :empr_ids AND Sai.DT_EMIS BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD')
        AND Sai.SIT_NF <> 'C'
        AND NVL(CASE WHEN :livro='PIS' THEN Ite.VLR_PIS ELSE Ite.VLR_COFINS END,0) <> 0)

  + (SELECT NVL(SUM(CASE WHEN Dem.IND_OPERACAO = 0 THEN (CASE WHEN :livro='PIS' THEN Dem.VLR_PIS ELSE Dem.VLR_COFINS END)
                         ELSE (CASE WHEN :livro='PIS' THEN Dem.VLR_PIS ELSE Dem.VLR_COFINS END)*-1 END),0)
       FROM FOCCO3I.TSPED_INF_DOC Dem JOIN FOCCO3I.TSPED_PISCOFINS Apu ON Apu.ID = Dem.TSPED_ID
      WHERE Apu.EMPR_ID IN :empr_ids AND Apu.DT_REFERENCIA BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD'))

  + (SELECT NVL(SUM(CASE WHEN :livro='PIS' THEN Ret.VLR_DED_ANT_PIS ELSE Ret.VLR_DED_ANT_COFINS END),0)
       FROM FOCCO3I.TSPED_RETENCAO Ret JOIN FOCCO3I.TSPED_PISCOFINS Apu ON Apu.ID = Ret.TSPED_ID
      WHERE Apu.EMPR_ID IN :empr_ids AND Apu.DT_REFERENCIA BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD'))

  + (SELECT NVL(ROUND(SUM(tmo.BASE_PIS_COFINS / tmo.TP_CREDITO * (CASE WHEN :livro='COFINS' THEN 0.0760 ELSE 0.0165 END)
         * (CASE WHEN Bx.DATA_BAIXA IS NOT NULL AND Bx.DATA_BAIXA BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD')
                 THEN LEAST(EXTRACT(DAY FROM Bx.DATA_BAIXA),30)/30 ELSE 1 END)),2),0)
       FROM FOCCO3I.TBEM_MOEDA tmo JOIN FOCCO3I.TBEM tb ON tb.ID = tmo.TBEM_ID
       LEFT JOIN (SELECT TBEM_ID, MIN(DATA) DATA_BAIXA FROM FOCCO3I.TBAIXAS GROUP BY TBEM_ID) Bx ON Bx.TBEM_ID = tb.ID
      WHERE tb.EMPR_ID IN :empr_ids AND NVL(tmo.TP_CREDITO,100) NOT IN (0,100)
        AND TRUNC(tb.DATA_AQ,'MM') <= TRUNC(TO_DATE(:fim,'YYYY-MM-DD'),'MM')
        AND ADD_MONTHS(TRUNC(tb.DATA_AQ,'MM'), tmo.TP_CREDITO - 1) >= TRUNC(TO_DATE(:ini,'YYYY-MM-DD'),'MM')
        AND (Bx.DATA_BAIXA IS NULL OR Bx.DATA_BAIXA >= TO_DATE(:ini,'YYYY-MM-DD')))

  + (SELECT NVL(ROUND(SUM((Tmo.BASE_PIS_COFINS/((100/NULLIF(Perce.PERC_DEP,0))*12)) * (CASE WHEN :livro='COFINS' THEN 0.0760 ELSE 0.0165 END)
         * (CASE WHEN Bx.DATA_BAIXA IS NOT NULL AND Bx.DATA_BAIXA BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD')
                 THEN LEAST(EXTRACT(DAY FROM Bx.DATA_BAIXA),30)/30 ELSE 1 END)),2),0)
       FROM FOCCO3I.TBEM_MOEDA tmo JOIN FOCCO3I.TBEM tb ON tb.ID = tmo.TBEM_ID
       JOIN FOCCO3I.TBEM_DEP Perce ON Perce.TBEM_MOEDA_ID = tmo.ID
       LEFT JOIN (SELECT TBEM_ID, MIN(DATA) DATA_BAIXA FROM FOCCO3I.TBAIXAS GROUP BY TBEM_ID) Bx ON Bx.TBEM_ID = tb.ID
      WHERE tb.EMPR_ID IN :empr_ids AND NVL(tmo.TP_CREDITO,100) = 0
        AND TRUNC(tb.DATA_AQ,'MM') <= TRUNC(TO_DATE(:fim,'YYYY-MM-DD'),'MM')
        AND ADD_MONTHS(TRUNC(tb.DATA_AQ,'MM'), ((100/NULLIF(Perce.PERC_DEP,0))*12) - 1) >= TRUNC(TO_DATE(:ini,'YYYY-MM-DD'),'MM')
        AND (Bx.DATA_BAIXA IS NULL OR Bx.DATA_BAIXA >= TO_DATE(:ini,'YYYY-MM-DD')))

  + (SELECT NVL(SUM(CASE WHEN :livro='PIS' THEN Tp.VLR_PIS ELSE Tp.VLR_COFINS END),0)
       FROM FOCCO3I.TSPED_PATRIMONIO tp JOIN FOCCO3I.TSPED_PISCOFINS Apu ON Apu.ID = tp.TSPED_ID
      WHERE Apu.EMPR_ID IN :empr_ids AND Apu.DT_REFERENCIA BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD'))

  + (SELECT NVL(SUM((CASE WHEN :livro='PIS' THEN NVL(Aj.VLR_AJUSTE_PIS,0) ELSE NVL(Aj.VLR_AJUSTE_COFINS,0) END)
         * (CASE WHEN Aj.IND_TIPO_AJUSTE = 'C' THEN (CASE WHEN Aj.IND_AJUSTE = 0 THEN -1 ELSE 1 END)
                 ELSE (CASE WHEN Aj.IND_AJUSTE = 0 THEN 1 ELSE -1 END) END)),0)
       FROM FOCCO3I.TSPED_AJ_CRE_CONTR Aj JOIN FOCCO3I.TSPED_PISCOFINS Apu ON Apu.ID = Aj.TSPED_ID
      WHERE Apu.EMPR_ID IN :empr_ids AND Apu.DT_REFERENCIA BETWEEN TO_DATE(:ini,'YYYY-MM-DD') AND TO_DATE(:fim,'YYYY-MM-DD')
        AND NVL(Aj.IND_TIPO_AJUSTE,'C') <> 'P'
        AND (CASE WHEN :livro='PIS' THEN NVL(Aj.VLR_AJUSTE_PIS,0) ELSE NVL(Aj.VLR_AJUSTE_COFINS,0) END) <> 0) AS SALDO
FROM DUAL
""").bindparams(bindparam("empr_ids", expanding=True))


def apuracao_pis_cofins_mensal(conn: Connection, empr_ids: list[int], ano: int, mes: int) -> dict[str, float]:
    """Valor a recolher de PIS e de COFINS no mês (réplica do relatório oficial "Apuração PIS/COFINS" do
    Focco, sem a quebra por CFOP). Saldo positivo = crédito a transportar → recolher = 0."""
    ini = date(ano, mes, 1)
    fim = date(ano + (1 if mes == 12 else 0), 1 if mes == 12 else mes + 1, 1) - timedelta(days=1)
    saida: dict[str, float] = {}
    for livro in ("PIS", "COFINS"):
        saldo = conn.execute(SQL_APURACAO_PIS_COFINS, {
            "livro": livro, "empr_ids": empr_ids, "ini": ini.isoformat(), "fim": fim.isoformat(),
        }).scalar()
        saida[livro] = max(-float(saldo or 0), 0.0)
    return saida
