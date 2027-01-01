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
    # Planejamento de Atividades (Fase 1): catálogo canônico de atividades e perfis de empresa.
    ("utilitarios/gestao/catalogo", "Gestão Operacional › Catálogo de atividades", "Utilitários"),
    ("utilitarios/gestao/perfis", "Gestão Operacional › Perfis de empresa", "Utilitários"),
    ("utilitarios/gestao/vinculos", "Gestão Operacional › Vínculo com o legado", "Utilitários"),
    ("utilitarios/gestao/setores", "Gestão Operacional › Setores", "Utilitários"),
    # Id mantido (gestao/planejamento) para não invalidar permissões já concedidas: só a tela mudou de
    # lugar no menu (agora é uma aba de Utilitários), o id da Central de Acesso continua o mesmo.
    ("gestao/planejamento", "Gestão Operacional › Planejamento mensal (De Acordo)", "Utilitários"),
    ("gestao/ocorrencias", "Atividades e ocorrências", "Gestão Operacional"),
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
# Catálogo/perfis do Planejamento de Atividades: quem edita qualquer uma das duas abas pode gravar na outra
# (catálogo e perfis se referenciam o tempo todo — separar a permissão deixaria o cadastro inconsistente).
_PLAN_CAD = ("utilitarios/gestao/catalogo", "utilitarios/gestao/perfis")
# Códigos/prazos do MIT: cadastro de apoio movido para dentro da tela do Catálogo (aba "Documentos e
# validação" do modelo MIT) — não é mais uma tela própria de Utilitários.
_VALIDACOES = ("utilitarios/gestao/catalogo",)
_VINCULOS = ("utilitarios/gestao/vinculos",)
_SETORES = ("utilitarios/gestao/setores",)


def _telas_lista(params: Mapping[str, str]) -> tuple[str, ...]:
    """Valores de lista (combobox): "orgao" é cadastro de Intimações; os demais são do Catálogo."""
    return (TELA_CADASTROS,) if params.get("categoria") == "orgao" else _PLAN_CAD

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
    "GET /api/gestao/atividades/{aid}/comentarios": (_GESTAO, VER),
    "POST /api/gestao/atividades/{aid}/comentarios": (("gestao/fiscais",), EDITAR),
    "PUT /api/gestao/atividades/{aid}/comentarios/{cid}": (("gestao/fiscais",), EDITAR),
    "DELETE /api/gestao/atividades/{aid}/comentarios/{cid}": (("gestao/fiscais",), EDITAR),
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
    "DELETE /api/gestao/balancete/regras/{competencia}": (_CAD, EDITAR),
    "POST /api/gestao/balancete/competencias/{competencia}/ocultar": (_CAD, EDITAR),
    "POST /api/gestao/balancete/competencias/{competencia}/gerar": (_CAD, EDITAR),
    "GET /api/gestao/balancete/comentarios": (("gestao/contabeis", TELA_CADASTROS), VER),
    "POST /api/gestao/balancete/comentarios": (("gestao/contabeis",), EDITAR),
    "PUT /api/gestao/balancete/comentarios/{cid}": (("gestao/contabeis",), EDITAR),
    "DELETE /api/gestao/balancete/comentarios/{cid}": (("gestao/contabeis",), EDITAR),
    # Calendário de dias não úteis (prazo em dia útil do balancete)
    "GET /api/gestao/calendarios": ((TELA_CALENDARIO, TELA_CADASTROS), VER),
    "POST /api/gestao/calendarios": (_CAL, EDITAR),
    "PUT /api/gestao/calendarios/{cid}": (_CAL, EDITAR),
    "DELETE /api/gestao/calendarios/{cid}": (_CAL, EDITAR),
    "PUT /api/gestao/calendarios/{cid}/dias": (_CAL, EDITAR),
    "DELETE /api/gestao/calendarios/{cid}/dias/{data}": (_CAL, EDITAR),
    # Planejamento de Atividades (Fase 1): catálogo canônico, perfis de empresa e exceções pontuais.
    "GET /api/gestao/atividades-modelo": (_PLAN_CAD, VER),
    "POST /api/gestao/atividades-modelo": (_PLAN_CAD, EDITAR),
    "PUT /api/gestao/atividades-modelo/{mid}": (_PLAN_CAD, EDITAR),
    "DELETE /api/gestao/atividades-modelo/{mid}": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/atividades-modelo/{mid}/pre-visualizar": (_PLAN_CAD, VER),
    # Motor de comprovação fiscal (Fase 6): tipos de documento/regras por modelo ficam na mesma permissão do
    # Catálogo (cadastram juntos); os cadastros de apoio do MIT têm tela própria.
    "GET /api/gestao/atividades-modelo/{mid}/tipos-documento": (_PLAN_CAD, VER),
    "PUT /api/gestao/atividades-modelo/{mid}/tipos-documento/{tid}": (_PLAN_CAD, EDITAR),
    "DELETE /api/gestao/atividades-modelo/{mid}/tipos-documento/{tid}": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/atividades-modelo/{mid}/regras-validacao": (_PLAN_CAD, VER),
    "PUT /api/gestao/atividades-modelo/{mid}/regras-validacao/{rid}": (_PLAN_CAD, EDITAR),
    "DELETE /api/gestao/atividades-modelo/{mid}/regras-validacao/{rid}": (_PLAN_CAD, EDITAR),
    # Mapeador visual (subir um documento de exemplo e clicar no campo) — mesma permissão do Catálogo.
    "POST /api/gestao/validacao/exemplos/pdf": (_PLAN_CAD, EDITAR),
    "POST /api/gestao/validacao/exemplos/xml": (_PLAN_CAD, EDITAR),
    "POST /api/gestao/validacao/exemplos/sugerir-campo": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/validacao/exemplos/anexos": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/validacao/exemplos/anexos/{aid}": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/validacao/exemplos/anexos/{aid}/arquivo": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/mit/codigos": (_VALIDACOES, VER),
    "PUT /api/gestao/mit/codigos/{cid}": (_VALIDACOES, EDITAR),
    "DELETE /api/gestao/mit/codigos/{cid}": (_VALIDACOES, EDITAR),
    "GET /api/gestao/mit/prazos": (_VALIDACOES, VER),
    "PUT /api/gestao/mit/prazos/{pid}": (_VALIDACOES, EDITAR),
    "DELETE /api/gestao/mit/prazos/{pid}": (_VALIDACOES, EDITAR),
    "GET /api/gestao/perfis": (_PLAN_CAD, VER),
    "POST /api/gestao/perfis": (_PLAN_CAD, EDITAR),
    "PUT /api/gestao/perfis/{pid}": (_PLAN_CAD, EDITAR),
    "DELETE /api/gestao/perfis/{pid}": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/perfis/{pid}/atividades": (_PLAN_CAD, VER),
    "PUT /api/gestao/perfis/{pid}/atividades": (_PLAN_CAD, EDITAR),
    "DELETE /api/gestao/perfis/{pid}/atividades/{rid}": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/perfis/pendencias": (_PLAN_CAD, VER),
    "GET /api/gestao/empresas": (_GESTAO, VER),
    "POST /api/gestao/empresas": (_CAD, EDITAR),
    "PUT /api/gestao/empresas/{eid}": (_CAD, EDITAR),
    "DELETE /api/gestao/empresas/{eid}": (_CAD, EDITAR),
    "GET /api/gestao/empresas/{empresa}/perfis": (_PLAN_CAD, VER),
    "PUT /api/gestao/empresas/{empresa}/perfis": (_PLAN_CAD, EDITAR),
    "DELETE /api/gestao/empresas/{empresa}/perfis/{rid}": (_PLAN_CAD, EDITAR),
    "PUT /api/gestao/empresas/{empresa}/perfis/{rid}/decisao": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/empresas/{empresa}/excecoes": (_PLAN_CAD, VER),
    "PUT /api/gestao/empresas/{empresa}/excecoes": (_PLAN_CAD, EDITAR),
    "DELETE /api/gestao/empresas/{empresa}/excecoes/{rid}": (_PLAN_CAD, EDITAR),
    "GET /api/gestao/empresas/{empresa}/inscricoes": (_CAD, VER),
    "PUT /api/gestao/empresas/{empresa}/inscricoes": (_CAD, EDITAR),
    "DELETE /api/gestao/empresas/{empresa}/inscricoes/{rid}": (_CAD, EDITAR),
    "GET /api/gestao/empresas/{empresa}/estabelecimentos": (_CAD, VER),
    "PUT /api/gestao/empresas/{empresa}/estabelecimentos": (_CAD, EDITAR),
    "DELETE /api/gestao/empresas/{empresa}/estabelecimentos/{rid}": (_CAD, EDITAR),
    # Responsável (pessoa) pela empresa, com vigência — Setores (organograma).
    "GET /api/gestao/empresas/{empresa}/responsaveis": (_CAD, VER),
    "PUT /api/gestao/empresas/{empresa}/responsaveis": (_CAD, EDITAR),
    "DELETE /api/gestao/empresas/{empresa}/responsaveis/{rid}": (_CAD, EDITAR),
    # Setores: hierarquia de pessoas (organograma), com vigência e exceções de subordinação múltipla — tela
    # própria de Utilitários (como Calendário/Catálogo/Perfis), não a de Cadastros.
    "GET /api/gestao/setores": (_SETORES, VER),
    "POST /api/gestao/setores": (_SETORES, EDITAR),
    "PUT /api/gestao/setores/{sid}": (_SETORES, EDITAR),
    "DELETE /api/gestao/setores/{sid}": (_SETORES, EDITAR),
    "PUT /api/gestao/setores/membros": (_SETORES, EDITAR),
    "DELETE /api/gestao/setores/membros/{mid}": (_SETORES, EDITAR),
    # Parametrização tributária por empresa/ano (regime cadastrado p/ o motor do MIT comparar) — Cadastros;
    # catálogo global de código de receita esperado fica junto dos outros cadastros de apoio do MIT.
    "GET /api/gestao/empresas/{empresa}/parametrizacao-tributaria": (_CAD, VER),
    "PUT /api/gestao/empresas/{empresa}/parametrizacao-tributaria": (_CAD, EDITAR),
    "DELETE /api/gestao/empresas/{empresa}/parametrizacao-tributaria/{rid}": (_CAD, EDITAR),
    "GET /api/gestao/codigos-receita": (_VALIDACOES, VER),
    "PUT /api/gestao/codigos-receita/{rid}": (_VALIDACOES, EDITAR),
    "DELETE /api/gestao/codigos-receita/{rid}": (_VALIDACOES, EDITAR),
    "GET /api/gestao/empresas/{empresa}/codigo-receita-excecoes": (_CAD, VER),
    "PUT /api/gestao/empresas/{empresa}/codigo-receita-excecoes": (_CAD, EDITAR),
    "DELETE /api/gestao/empresas/{empresa}/codigo-receita-excecoes/{rid}": (_CAD, EDITAR),
    "GET /api/gestao/empresas/{empresa}/parcelamentos": (_CAD, VER),
    "PUT /api/gestao/empresas/{empresa}/parcelamentos": (_CAD, EDITAR),
    "DELETE /api/gestao/empresas/{empresa}/parcelamentos/{rid}": (_CAD, EDITAR),
    "GET /api/gestao/prefeituras": (_VALIDACOES, VER),
    "PUT /api/gestao/prefeituras/{rid}": (_VALIDACOES, EDITAR),
    "DELETE /api/gestao/prefeituras/{rid}": (_VALIDACOES, EDITAR),
    "GET /api/gestao/empresas/{empresa}/prefeituras": (_CAD, VER),
    "PUT /api/gestao/empresas/{empresa}/prefeituras": (_CAD, EDITAR),
    # Cadastro genérico de valores de lista (combobox com busca e criação inline): "orgao" é de Intimações
    # (Cadastros); "departamento"/"referencia_normativa" são do Catálogo — regra por parâmetro da rota.
    "GET /api/gestao/listas/{categoria}": (_telas_lista, VER),
    "POST /api/gestao/listas/{categoria}": (_telas_lista, EDITAR),
    "PUT /api/gestao/listas/{categoria}/{vid}": (_telas_lista, EDITAR),
    "DELETE /api/gestao/listas/{categoria}/{vid}": (_telas_lista, EDITAR),
    # Planejamento mensal · De Acordo (Fase 2): uma única tela cobre elaborar, submeter, aprovar, devolver e liberar.
    "POST /api/gestao/planejamento/gerar": (("gestao/planejamento",), EDITAR),
    "GET /api/gestao/planejamento/{competencia}": (("gestao/planejamento",), VER),
    "GET /api/gestao/planejamento/{competencia}/itens": (("gestao/planejamento",), VER),
    "PUT /api/gestao/planejamento/{competencia}/itens/{iid}": (("gestao/planejamento",), EDITAR),
    "POST /api/gestao/planejamento/{competencia}/submeter": (("gestao/planejamento",), EDITAR),
    "POST /api/gestao/planejamento/{competencia}/aprovar": (("gestao/planejamento",), EDITAR),
    "POST /api/gestao/planejamento/{competencia}/devolver": (("gestao/planejamento",), EDITAR),
    "POST /api/gestao/planejamento/{competencia}/liberar": (("gestao/planejamento",), EDITAR),
    "POST /api/gestao/planejamento/{competencia}/versao-complementar": (("gestao/planejamento",), EDITAR),
    "POST /api/gestao/planejamento/{competencia}/gerar-complementar": (("gestao/planejamento",), EDITAR),
    "DELETE /api/gestao/planejamento/{competencia}": (("gestao/planejamento",), EDITAR),
    # Execução de ocorrências (Fase 4): leitura para quem vê a tela; mudança de status/checklist/evidência é do
    # responsável (verificado no service) ou gestor; dependências e revisão são checadas também no service.
    "GET /api/gestao/ocorrencias": (("gestao/ocorrencias",), VER),
    "GET /api/gestao/ocorrencias/{oid}": (("gestao/ocorrencias",), VER),
    "PUT /api/gestao/ocorrencias/{oid}/status": (("gestao/ocorrencias",), EDITAR),
    "PUT /api/gestao/ocorrencias/{oid}/checklist/{item_id}": (("gestao/ocorrencias",), EDITAR),
    "POST /api/gestao/ocorrencias/{oid}/checklist/{item_id}/iniciar": (("gestao/ocorrencias",), EDITAR),
    "POST /api/gestao/ocorrencias/{oid}/evidencias": (("gestao/ocorrencias",), EDITAR),
    "POST /api/gestao/ocorrencias/{oid}/evidencias/{eid}/anexos": (("gestao/ocorrencias",), EDITAR),
    "GET /api/gestao/ocorrencias/{oid}/evidencias/{eid}/anexos/{aid}/arquivo": (("gestao/ocorrencias",), VER),
    "DELETE /api/gestao/ocorrencias/{oid}/evidencias/{eid}/anexos/{aid}": (("gestao/ocorrencias",), EDITAR),
    "POST /api/gestao/ocorrencias/{oid}/evidencias/{eid}/validar": (("gestao/ocorrencias",), EDITAR),
    "GET /api/gestao/ocorrencias/{oid}/evidencias/{eid}/validacoes": (("gestao/ocorrencias",), VER),
    "POST /api/gestao/ocorrencias/{oid}/evidencias/{eid}/validacoes/{vid}/liberar": (("gestao/ocorrencias",), EDITAR),
    "POST /api/gestao/ocorrencias/{oid}/evidencias/{eid}/validacoes/{vid}/recusar": (("gestao/ocorrencias",), EDITAR),
    "POST /api/gestao/ocorrencias/{oid}/revisao": (("gestao/ocorrencias",), EDITAR),
    "PUT /api/gestao/ocorrencias/{oid}/dependencias": (("gestao/ocorrencias",), EDITAR),
    "DELETE /api/gestao/ocorrencias/{oid}/dependencias/{dep_id}": (("gestao/ocorrencias",), EDITAR),
    "GET /api/gestao/ocorrencias/{oid}/comentarios": (("gestao/ocorrencias",), VER),
    "POST /api/gestao/ocorrencias/{oid}/comentarios": (("gestao/ocorrencias",), EDITAR),
    "PUT /api/gestao/ocorrencias/{oid}/comentarios/{cid}": (("gestao/ocorrencias",), EDITAR),
    "DELETE /api/gestao/ocorrencias/{oid}/comentarios/{cid}": (("gestao/ocorrencias",), EDITAR),
    # Vínculo com o legado (Fase 3): mapeamento é configuração (gestor); reconciliar também.
    "GET /api/gestao/vinculos/mapeamento": (_VINCULOS, VER),
    "PUT /api/gestao/vinculos/mapeamento": (_VINCULOS, EDITAR),
    "DELETE /api/gestao/vinculos/mapeamento/{mid}": (_VINCULOS, EDITAR),
    "GET /api/gestao/vinculos": (_VINCULOS, VER),
    "POST /api/gestao/vinculos/reconciliar": (_VINCULOS, EDITAR),
    # Indicadores (Fase 5): reaproveita a tela "gestao" (Visão geral) já existente — sem tela nova.
    "GET /api/gestao/indicadores": (("gestao",), VER),
}
