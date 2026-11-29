"""Leitura do Focco (FOCCO3I), somente SELECT: empresas, plano de contas e as empresas de cada conta.

Plano: TCTA_CTAB — códigos de 1, 2, 4, 6 e 10 dígitos (níveis 1 a 5); o reduzido (COD_RED) existe nas
analíticas. Conta encerrada = DT_FINAL anterior a hoje (vigente = 2999-12-31). As mesmas consultas do
ProSystem · Contabilidade (relatório de balancete e cadastros do Focco).
"""
from typing import Any

from sqlalchemy import Connection, text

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
