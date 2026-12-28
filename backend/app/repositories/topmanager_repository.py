"""Leitura do TopManager, somente SELECT: empresas "folha" que não fecham balancete no Focco.

TbUne é a árvore de unidades do grupo (`NrUneNiv`: 1 = holding/grupo, 2 = nó intermediário, 3 = empresa/
estabelecimento real — a mesma que tem CNPJ próprio). O CNPJ fica em TbPes (`NrPesCpj`, 14 dígitos, sem
máscara), ligada por `TbUne.CdPes`.
"""
from sqlalchemy import Connection, text

SQL_EMPRESAS = text("""
SELECT u.CdUne, u.NmUne, p.NrPesCpj
  FROM TbUne u
  JOIN TbPes p ON p.CdPes = u.CdPes
 WHERE u.NrUneNiv = 3 AND p.NrPesCpj IS NOT NULL
 ORDER BY u.CdUne
""")


def empresas(conn: Connection) -> list[tuple[int, str, str]]:
    return [(int(cd), str(nome or "").strip(), str(cnpj or "").strip()) for cd, nome, cnpj in conn.execute(SQL_EMPRESAS)]
