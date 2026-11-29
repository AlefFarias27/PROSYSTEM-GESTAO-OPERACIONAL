"""Catálogo das telas do sistema para a Central de Acesso e o mapa rota da API → tela.

As chaves das telas são os ids do menu do front (`frontend/src/components/layout/menu.ts` e, nos
Utilitários, `utilitarios.ts`). Tela nova no menu = entrada nova em TELAS; rota nova na API = entrada
nova em ROTAS (rota sem regra é negada, e `tests/test_acesso_api.py` falha apontando qual ficou de fora).
"""
from collections.abc import Callable, Mapping

VER, EDITAR = "ver", "editar"
NIVEIS = (VER, EDITAR)

# (id, nome, grupo) na ordem do menu.
TELAS: tuple[tuple[str, str, str], ...] = (
    ("gestao", "Visão geral", "Gestão Operacional"),
    ("gestao/contabeis", "Fechamento contábil (balancete)", "Gestão Operacional"),
    ("gestao/certificados", "Certificados digitais", "Gestão Operacional"),
    ("gestao/fiscais", "Obrigações fiscais", "Gestão Operacional"),
    ("gestao/tramita", "Processos Tramita", "Gestão Operacional"),
    ("gestao/intimacoes", "Intimações fiscais", "Gestão Operacional"),
    # Utilitários: um item por módulo e cada utilitário é uma aba (frontend `utilitarios.ts`).
    ("utilitarios/gestao/cadastros", "Gestão Operacional › Cadastros", "Utilitários"),
    ("utilitarios/gestao/calendario", "Gestão Operacional › Calendário", "Utilitários"),
    ("acesso", "Central de Acesso", "Administração"),
)
IDS_TELAS = frozenset(t[0] for t in TELAS)

# Gestão Operacional: as telas operacionais leem a mesma base; os cadastros (gestor) gravam tudo.
TELA_CADASTROS = "utilitarios/gestao/cadastros"
TELA_CALENDARIO = "utilitarios/gestao/calendario"
_OPER = ("gestao", "gestao/certificados", "gestao/contabeis", "gestao/fiscais", "gestao/tramita", "gestao/intimacoes")
_GESTAO = _OPER + (TELA_CADASTROS, TELA_CALENDARIO)
_CAD = (TELA_CADASTROS,)
_CAL = (TELA_CALENDARIO,)

LIVRE: tuple[str, ...] = ()  # qualquer usuário logado

# Telas exigidas: tupla fixa ou função dos parâmetros da rota.
Telas = tuple[str, ...] | Callable[[Mapping[str, str]], tuple[str, ...]]

# "MÉTODO /caminho/{param}" → (telas — basta UMA —, nível exigido).
ROTAS: dict[str, tuple[Telas, str]] = {
    # Central de Acesso
    "GET /api/acesso/me": (LIVRE, VER),
    "GET /api/acesso/telas": (("acesso",), VER),
    "GET /api/acesso/usuarios": (("acesso",), VER),
    "PUT /api/acesso/usuarios/{username}": (("acesso",), EDITAR),
    "DELETE /api/acesso/usuarios/{username}": (("acesso",), EDITAR),
    "GET /api/acesso/perfis": (("acesso",), VER),
    "POST /api/acesso/perfis": (("acesso",), EDITAR),
    "PUT /api/acesso/perfis/{pid}": (("acesso",), EDITAR),
    "DELETE /api/acesso/perfis/{pid}": (("acesso",), EDITAR),
    # Gestão Operacional: leitura para quem vê alguma tela do módulo (a API filtra por responsável);
    # acompanhamento = editar a tela operacional; cadastros = editar a tela de Cadastros (gestor).
    "GET /api/gestao/contexto": (_GESTAO, VER),
    "GET /api/gestao/registros": (_GESTAO, VER),
    "GET /api/gestao/atividades/{aid}/conclusoes": (_GESTAO, VER),
    "POST /api/gestao/atividades/{aid}/concluir": (("gestao/fiscais",), EDITAR),
    "POST /api/gestao/atividades/{aid}/desfazer": (("gestao/fiscais",), EDITAR),
    "PUT /api/gestao/processos/{pid}/acompanhamento": (("gestao/tramita",), EDITAR),
    "PUT /api/gestao/intimacoes/{iid}/acompanhamento": (("gestao/intimacoes",), EDITAR),
    "POST /api/gestao/obrigacoes": (_CAD, EDITAR),
    "PUT /api/gestao/obrigacoes/{oid}": (_CAD, EDITAR),
    "DELETE /api/gestao/obrigacoes/{oid}": (_CAD, EDITAR),
    "POST /api/gestao/certificados": (_CAD, EDITAR),
    "PUT /api/gestao/certificados/{cid}": (_CAD, EDITAR),
    "DELETE /api/gestao/certificados/{cid}": (_CAD, EDITAR),
    "POST /api/gestao/atividades": (_CAD, EDITAR),
    "PUT /api/gestao/atividades/{aid}": (_CAD, EDITAR),
    "DELETE /api/gestao/atividades/{aid}": (_CAD, EDITAR),
    "POST /api/gestao/processos": (_CAD, EDITAR),
    "PUT /api/gestao/processos/{pid}": (_CAD, EDITAR),
    "DELETE /api/gestao/processos/{pid}": (_CAD, EDITAR),
    "POST /api/gestao/intimacoes": (_CAD, EDITAR),
    "PUT /api/gestao/intimacoes/{iid}": (_CAD, EDITAR),
    "DELETE /api/gestao/intimacoes/{iid}": (_CAD, EDITAR),
    # Fechamento do balancete: a árvore na tela contábil (e nos Cadastros, para o gestor ver as regras resolvidas);
    # marcar = editar a tela contábil (e ser o responsável pela conta no mês ou o gestor); regras = Cadastros.
    "GET /api/gestao/balancete": (("gestao/contabeis", TELA_CADASTROS), VER),
    "PUT /api/gestao/balancete/situacao": (("gestao/contabeis",), EDITAR),
    "GET /api/gestao/balancete/resumo": (_GESTAO, VER),
    "GET /api/gestao/balancete/regras": (_CAD, VER),
    "PUT /api/gestao/balancete/prazos": (_CAD, EDITAR),
    "DELETE /api/gestao/balancete/prazos/{rid}": (_CAD, EDITAR),
    "PUT /api/gestao/balancete/responsaveis": (_CAD, EDITAR),
    "DELETE /api/gestao/balancete/responsaveis/{rid}": (_CAD, EDITAR),
    # Calendário de dias não úteis (prazo em dia útil do balancete)
    "GET /api/gestao/calendarios": ((TELA_CALENDARIO, TELA_CADASTROS), VER),
    "POST /api/gestao/calendarios": (_CAL, EDITAR),
    "PUT /api/gestao/calendarios/{cid}": (_CAL, EDITAR),
    "DELETE /api/gestao/calendarios/{cid}": (_CAL, EDITAR),
    "PUT /api/gestao/calendarios/{cid}/dias": (_CAL, EDITAR),
    "DELETE /api/gestao/calendarios/{cid}/dias/{data}": (_CAL, EDITAR),
}
