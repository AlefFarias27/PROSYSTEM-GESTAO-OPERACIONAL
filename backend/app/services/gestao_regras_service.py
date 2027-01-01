"""Motor de regras de validação (Fase 6, genérico, sem acesso a banco — só funções puras sobre um
`Contexto` já montado por `gestao_validacao_service.py`). Cada `GestaoRegraValidacao.operacao` é uma destas
funções; `parametros_json` dá os campos envolvidos (por `{"documento": codigo_tipo_documento, "campo": nome
logico}`), que vêm dos campos extraídos pelo motor de extração (`gestao_extracao_service.py`).

O MIT usa estas operações para suas ~30 verificações (A1–F4), mas nenhuma delas é específica do MIT — uma
atividade fiscal nova só precisa de um novo conjunto de `GestaoRegraValidacao` reaproveitando o catálogo
abaixo (`_OPERACOES`), salvo necessidade real de uma operação genuinamente nova.

Status nunca é presumido: campo ausente, documento não anexado ou configuração sem dado de comparação sempre
viram `nao_verificado`, nunca `ok`.
"""
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

from app.models.gestao_validacao import GestaoRegraValidacao
from app.services.vencimento_service import mes_deslocado


@dataclass
class Contexto:
    empresa: str
    empresa_regime: str | None
    # Regime de PIS/COFINS cadastrado (mesmo domínio de `empresa_regime`, comparado por
    # `campo_igual_cadastro` com `parametros.compararCom="regimePisCofins"`).
    empresa_regime_pis_cofins: str | None = None
    empresa_cnpj: str = ""
    inscricoes_estaduais: dict[str, str] = field(default_factory=dict)  # UF -> número da inscrição
    estabelecimentos: dict[str, str] = field(default_factory=dict)  # apelido (minúsculo) -> CNPJ completo
    # Apelido do estabelecimento desta ocorrência (modelo `por_estabelecimento`) — usado como padrão pelas
    # regras de estabelecimento quando `parametros.apelido` vem vazio (1 modelo cobrindo N estabelecimentos).
    estabelecimento_atual: str = ""
    # apelido (minúsculo) -> {"debito","credito","recolher","saldo_credor"} calculados do Focco p/ a competência
    apuracao_icms_focco: dict[str, dict[str, float]] = field(default_factory=dict)
    apuracao_ipi_focco: dict[str, dict[str, float]] = field(default_factory=dict)
    prazo_ocorrencia: str = ""  # prazo_interno_efetivo da própria ocorrência, "AAAA-MM-DD" (não o prazo do MIT)
    competencia: str = ""
    documentos: dict[str, dict[str, Any]] = field(default_factory=dict)
    erros_documento: dict[str, str] = field(default_factory=dict)
    hash_duplicado_em: dict[str, str] = field(default_factory=dict)  # tipo_documento_codigo -> "onde mais apareceu"
    codigos: dict[tuple[str, str], dict[str, str]] = field(default_factory=dict)  # (campo, codigo) -> {significado, regimeRelacionado}
    # Parametrização tributária vigente da empresa (MIT, checagem secundária de código de receita) — `None`
    # quando não há parametrização cadastrada para o exercício da competência (nunca cai noutro ano).
    parametrizacao_tributaria: dict[str, str] | None = None
    # (tributo, tributacaoLucro, enquadramento, momentoApuracao, regimePisCofins) -> código esperado.
    codigos_receita: dict[tuple[str, str, str, str, str], str] = field(default_factory=dict)
    codigos_receita_por_tributo: dict[str, set[str]] = field(default_factory=dict)  # tributo -> todos os códigos conhecidos
    excecoes_codigo_receita: dict[str, str] = field(default_factory=dict)  # tributo -> código (override da empresa)
    # Receita bruta do ano-calendário ANTERIOR ao da competência (nunca o corrente, ainda em curso) — base
    # da obrigatoriedade do Lucro Real (Lei 9.718/98, art. 14). `None` com Focco indisponível/empresa sem
    # grupo localizado — vira NÃO VERIFICADO, nunca presume.
    faturamento_ano_anterior: float | None = None
    # Receita bruta de vendas (Focco) do mês da PRÓPRIA competência — base de `receita_bate_focco` (confere
    # a Receita Bruta Auferida do PGDAS-D/Simples Nacional). `None` nas mesmas condições de
    # `faturamento_ano_anterior` (NÃO VERIFICADO, nunca presume).
    faturamento_mes: float | None = None
    # {"PIS": valor_a_recolher, "COFINS": valor_a_recolher} apurados no Focco para o mês da competência —
    # `None` com Focco indisponível/empresa sem grupo localizado (NÃO VERIFICADO, nunca presume).
    apuracao_pis_cofins: dict[str, float] | None = None
    prazo: dict[str, int | None] | None = None
    execucoes_mesmo_ano: list[dict[str, Any]] = field(default_factory=list)  # [{"competencia", "documentos"}]
    execucao_anterior_documentos: dict[str, dict[str, Any]] | None = None
    # A ocorrência já foi concluída alguma vez (mesmo que tenha voltado pra pendente por recusa de liberação)
    # — só nesse caso uma nova validação conta como retificação de verdade (`exigir_motivo_retificacao`).
    ja_concluida: bool = False
    motivo_retificacao: str = ""
    # Resultado do período (lucro/prejuízo) informado manualmente ao rodar a validação — não há apuração
    # mensal/trimestral de Lucro Real automatizável no Focco (só a ECF, anual e fechada bem depois).
    resultado_irpj: str = ""
    resultado_csll: str = ""
    versao_atual: int = 1
    hoje: date = field(default_factory=date.today)


@dataclass
class Resultado:
    status: str  # ok|alerta|erro|nao_verificado
    descricao: str = ""
    valor_esperado: str = ""
    valor_encontrado: str = ""
    origem: str = ""
    orientacao: str = ""


Ref = dict[str, str]


def _ref_valor(ctx: Contexto, ref: Ref) -> tuple[Any, str | None]:
    """Devolve (valor, mensagem de erro de leitura do documento — None se leu normalmente, mesmo que o campo
    em si esteja vazio)."""
    documento = ref.get("documento", "")
    campo = ref.get("campo", "")
    erro = ctx.erros_documento.get(documento)
    if erro:
        return None, erro
    if documento not in ctx.documentos:
        return None, f"Documento «{documento}» não anexado nesta evidência."
    return ctx.documentos[documento].get(campo), None


def _so_digitos(txt: str) -> str:
    return "".join(c for c in (txt or "") if c.isdigit())


_MESES_PT = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
    "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
}


def _competencia_normalizada(valor: str) -> tuple[int, int] | None:
    """Aceita tanto `MMAAAA` (XML) quanto "Mês/AAAA" por extenso (PDF) e devolve (mês, ano) comparável."""
    digitos = _so_digitos(valor)
    if len(digitos) == 6:
        return int(digitos[:2]), int(digitos[2:])
    partes = (valor or "").strip().lower().split("/")
    if len(partes) == 2 and partes[0] in _MESES_PT and partes[1].isdigit():
        return _MESES_PT[partes[0]], int(partes[1])
    return None


def _como_decimal(v: Any) -> Decimal | None:
    if isinstance(v, Decimal):
        return v
    if v is None:
        return None
    try:
        return Decimal(str(v).replace(",", "."))
    except InvalidOperation:
        return None


def _falha(regra: GestaoRegraValidacao) -> str:
    return regra.severidade if regra.severidade in ("erro", "alerta") else "alerta"


def _mascarar(campo: str, valor: str) -> str:
    """CPF/telefone nunca aparecem em claro num resultado de validação (exigência do pedido do MIT) — vale
    para qualquer campo cujo nome lógico contenha "cpf" ou "telefone"/"fone", não só os do MIT."""
    nome = (campo or "").lower()
    digitos = "".join(c for c in valor if c.isdigit())
    if "cpf" in nome and len(digitos) >= 4:
        return f"***.***.***-{digitos[-2:]}"
    if ("telefone" in nome or "fone" in nome) and len(digitos) >= 4:
        return f"{'*' * (len(digitos) - 4)}{digitos[-4:]}"
    return valor


def _valor_out(ref: Ref, valor: Any) -> str:
    return _mascarar(ref.get("campo", ""), str(valor))


# ---------------------------------------------------------------- operações ----
def _op_arquivo_presente(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    documento = p.get("documento", "")
    erro = ctx.erros_documento.get(documento)
    if erro:
        return Resultado(_falha(regra), erro, origem=documento, orientacao="Reenvie o arquivo correto.")
    if documento not in ctx.documentos:
        return Resultado(_falha(regra), f"«{documento}» não foi anexado.", origem=documento,
                         orientacao=f"Anexe o documento «{documento}».")
    return Resultado("ok", origem=documento)


def _op_campo_presente(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    ref = p.get("ref", {})
    valor, erro = _ref_valor(ctx, ref)
    origem = f"{ref.get('documento')}.{ref.get('campo')}"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, "", []):
        return Resultado(_falha(regra), "Campo ausente.", origem=origem,
                         orientacao="Confira se o documento está completo e no formato esperado.")
    return Resultado("ok", valor_encontrado=_valor_out(ref, valor), origem=origem)


def _op_campos_iguais(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    a_ref, b_ref = p.get("a", {}), p.get("b", {})
    a, erro_a = _ref_valor(ctx, a_ref)
    b, erro_b = _ref_valor(ctx, b_ref)
    origem = f"{a_ref.get('documento')}.{a_ref.get('campo')} × {b_ref.get('documento')}.{b_ref.get('campo')}"
    if erro_a or erro_b:
        return Resultado("nao_verificado", erro_a or erro_b or "", origem=origem)
    if a in (None, "") or b in (None, ""):
        return Resultado("nao_verificado", "Um dos dois campos não foi lido.", origem=origem)
    if p.get("competencia"):
        na, nb = _competencia_normalizada(str(a)), _competencia_normalizada(str(b))
        if na is None or nb is None:
            return Resultado("nao_verificado", "Competência em formato não reconhecido.", origem=origem)
        iguais = na == nb
    elif p.get("somenteDigitos"):
        iguais = _so_digitos(str(a)) == _so_digitos(str(b))
    elif p.get("ignorarZerosEsquerda"):
        iguais = _so_digitos(str(a)).lstrip("0") == _so_digitos(str(b)).lstrip("0")
    elif p.get("decimal"):
        tolerancia = _como_decimal(p.get("tolerancia", "0")) or Decimal("0")
        da, db = _como_decimal(a), _como_decimal(b)
        iguais = da is not None and db is not None and abs(da - db) <= tolerancia
    else:
        iguais = str(a).strip().lower() == str(b).strip().lower()
    esperado, encontrado = _valor_out(a_ref, a), _valor_out(b_ref, b)
    if iguais:
        return Resultado("ok", valor_esperado=esperado, valor_encontrado=encontrado, origem=origem)
    return Resultado(_falha(regra), "Os dois valores divergem.", valor_esperado=esperado, valor_encontrado=encontrado,
                     origem=origem, orientacao="Confira se os dois documentos são da mesma apuração.")


def _somar(ctx: Contexto, ref: dict) -> tuple[Decimal | None, str | None]:
    """`somaDe`/`igual` aceitam um campo `lista_decimal` direto, ou um `listaRef` (lista de registros) com
    `subcampo` a somar dentro de cada item."""
    if "listaRef" in ref:
        lista, erro = _ref_valor(ctx, ref["listaRef"])
        if erro:
            return None, erro
        subcampo = ref.get("subcampo", "")
        total = Decimal("0")
        for item in lista or []:
            v = _como_decimal(item.get(subcampo)) if isinstance(item, dict) else None
            if v is not None:
                total += v
        return total, None
    valor, erro = _ref_valor(ctx, ref)
    if erro:
        return None, erro
    if isinstance(valor, list):
        total = Decimal("0")
        for v in valor:
            d = _como_decimal(v)
            if d is not None:
                total += d
        return total, None
    return _como_decimal(valor), None


def _op_soma_igual(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    soma, erro_soma = _somar(ctx, p.get("somaDe", {}))
    igual, erro_igual = _ref_valor(ctx, p.get("igual", {}))
    origem = "soma × total"
    if erro_soma or erro_igual:
        return Resultado("nao_verificado", erro_soma or erro_igual or "", origem=origem)
    alvo = _como_decimal(igual)
    if soma is None or alvo is None:
        return Resultado("nao_verificado", "Um dos valores não foi lido.", origem=origem)
    tolerancia = _como_decimal(p.get("tolerancia", "0")) or Decimal("0")
    if abs(soma - alvo) <= tolerancia:
        return Resultado("ok", valor_esperado=str(alvo), valor_encontrado=str(soma), origem=origem)
    return Resultado(_falha(regra), "A soma não bate com o total.", valor_esperado=str(alvo), valor_encontrado=str(soma),
                     origem=origem, orientacao="Confira cada valor envolvido na soma.")


def _op_campo_em_tabela(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    campo_tabela = p.get("campoTabela", "")
    if "listaRef" in p:
        lista, erro = _ref_valor(ctx, p["listaRef"])
        if erro:
            return Resultado("nao_verificado", erro, origem=campo_tabela)
        subcampo = p.get("subcampo", "")
        nao_mapeados = sorted({str(item.get(subcampo)) for item in (lista or []) if isinstance(item, dict)
                               and (campo_tabela, str(item.get(subcampo))) not in ctx.codigos})
        if nao_mapeados:
            return Resultado("alerta", "Código não mapeado — cadastre o significado antes de confiar nesta checagem.",
                             valor_encontrado=", ".join(nao_mapeados), origem=campo_tabela,
                             orientacao=f"Cadastre {campo_tabela} em Utilitários › Validações.")
        return Resultado("ok", origem=campo_tabela)
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    if erro:
        return Resultado("nao_verificado", erro, origem=campo_tabela)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=campo_tabela)
    if (campo_tabela, str(valor)) not in ctx.codigos:
        return Resultado("alerta", "Código não mapeado — cadastre o significado antes de confiar nesta checagem.",
                         valor_encontrado=str(valor), origem=campo_tabela,
                         orientacao=f"Cadastre {campo_tabela}={valor} em Utilitários › Validações.")
    return Resultado("ok", valor_encontrado=str(valor), origem=campo_tabela)


def _rotular_codigo(ctx: Contexto, campo_tabela: str, codigo: str) -> str:
    """"2" vira "2 (Lucro Real Trimestral)" quando `gestao_mit_codigos` tem o significado cadastrado — só
    cosmético (relatório de validação), nunca usado na comparação em si."""
    entrada = ctx.codigos.get((campo_tabela, codigo))
    significado = entrada.get("significado") if entrada else ""
    return f"{codigo} ({significado})" if significado else codigo


def _op_campo_igual_cadastro(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    campo_tabela = p.get("campoTabela", "")
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    origem = f"{campo_tabela} × cadastro da empresa"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    entrada = ctx.codigos.get((campo_tabela, str(valor)))
    if entrada is None:
        return Resultado("alerta", "Código não mapeado — cadastre o significado antes de confiar nesta checagem.",
                         valor_encontrado=str(valor), origem=origem,
                         orientacao=f"Cadastre {campo_tabela}={valor} em Utilitários › Validações.")
    esperado = entrada.get("regimeRelacionado", "")
    if not esperado:
        return Resultado("nao_verificado", "Código cadastrado sem o regime correspondente.", origem=origem)
    # `compararCom` opcional — "regime" (padrão) usa `ctx.empresa_regime`; "regimePisCofins" usa o campo
    # irmão — permite reaproveitar esta mesma operação para checar PIS/COFINS sem duplicar código.
    valor_cadastro = ctx.empresa_regime_pis_cofins if p.get("compararCom") == "regimePisCofins" else ctx.empresa_regime
    if not valor_cadastro:
        return Resultado("nao_verificado", "Empresa sem regime cadastrado.", origem=origem)
    rotulo_esperado, rotulo_cadastro = _rotular_codigo(ctx, campo_tabela, esperado), _rotular_codigo(ctx, campo_tabela, valor_cadastro)
    if esperado == valor_cadastro:
        return Resultado("ok", valor_esperado=rotulo_esperado, valor_encontrado=rotulo_cadastro, origem=origem)
    return Resultado(_falha(regra), "O regime da apuração diverge do cadastro da empresa.",
                     valor_esperado=rotulo_esperado, valor_encontrado=rotulo_cadastro, origem=origem,
                     orientacao="Confira o regime cadastrado da empresa ou o código informado na apuração.")


def _op_dentro_do_prazo(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    origem = "prazo do MIT"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if not valor or ctx.prazo is None:
        return Resultado("nao_verificado", "Sem prazo do MIT configurado para esta competência.", origem=origem,
                         orientacao="Cadastre o prazo em Utilitários › Validações › Prazos do MIT.")
    chave = "diaLimiteInterno" if p.get("limite") == "interno" else "diaLimiteLegal"
    limite = ctx.prazo.get(chave)
    if limite is None:
        return Resultado("nao_verificado", "Prazo não configurado para esta competência.", origem=origem)
    try:
        dia = int(str(valor)[6:8]) if len(str(valor)) == 8 else datetime.strptime(str(valor), "%d/%m/%Y").day
    except (ValueError, IndexError):
        return Resultado("nao_verificado", "Data de encerramento ilegível.", origem=origem)
    if dia <= limite:
        return Resultado("ok", valor_esperado=f"até dia {limite}", valor_encontrado=f"dia {dia}", origem=origem)
    return Resultado(_falha(regra), "Encerramento além do prazo.", valor_esperado=f"até dia {limite}",
                     valor_encontrado=f"dia {dia}", origem=origem, orientacao="Registre a justificativa do atraso.")


def _op_comparacao_historica(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    ref = p.get("ref", {})
    valor, erro = _ref_valor(ctx, ref)
    origem = f"{ref.get('campo')} × meses anteriores do ano"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    divergentes = []
    for outra in ctx.execucoes_mesmo_ano:
        outro_valor = outra.get("documentos", {}).get(ref.get("documento", ""), {}).get(ref.get("campo", ""))
        if outro_valor not in (None, "") and str(outro_valor) != str(valor):
            divergentes.append(outra.get("competencia", "?"))
    if not divergentes:
        return Resultado("ok", valor_encontrado=str(valor), origem=origem)
    return Resultado(_falha(regra), "Valor diferente do usado em outros meses do mesmo ano.",
                     valor_encontrado=str(valor), origem=origem,
                     orientacao="Meses divergentes: " + ", ".join(sorted(divergentes)))


def _op_hash_duplicado(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    documento = p.get("documento", "")
    onde = ctx.hash_duplicado_em.get(documento)
    if onde:
        return Resultado(_falha(regra), "Este arquivo já foi anexado em outra empresa/competência.",
                         valor_encontrado=onde, origem=documento, orientacao="Confirme se não é o arquivo errado.")
    return Resultado("ok", origem=documento)


def _op_manual_necessario(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    return Resultado("nao_verificado", p.get("mensagem", "Sem fonte de dados no sistema — confira manualmente."))


def _op_sem_movimento_informativo(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    lista, erro_l = _ref_valor(ctx, p.get("refLista", {}))
    forma, erro_f = _ref_valor(ctx, p.get("refForma", {}))
    if erro_l or erro_f:
        return Resultado("nao_verificado", erro_l or erro_f or "")
    if not lista and not forma:
        return Resultado("ok", "Sem movimento e sem formaTributacao — opção de regime não registrada neste mês.")
    return Resultado("ok")


def _op_sem_repeticao(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    lista, erro = _ref_valor(ctx, p.get("listaRef", {}))
    origem = p.get("subcampo", "")
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    subcampo = p.get("subcampo", "")
    vistos: dict[str, int] = {}
    for item in lista or []:
        if isinstance(item, dict):
            v = str(item.get(subcampo))
            vistos[v] = vistos.get(v, 0) + 1
    repetidos = sorted(v for v, n in vistos.items() if n > 1)
    if not repetidos:
        return Resultado("ok", origem=origem)
    return Resultado(_falha(regra), "Valor repetido na lista.", valor_encontrado=", ".join(repetidos), origem=origem)


def _op_subcampo_igual_a_campo(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    lista, erro_l = _ref_valor(ctx, p.get("listaRef", {}))
    alvo, erro_a = _ref_valor(ctx, p.get("ref", {}))
    subcampo = p.get("subcampo", "")
    origem = subcampo
    if erro_l or erro_a:
        return Resultado("nao_verificado", erro_l or erro_a or "", origem=origem)
    divergentes = sorted({str(item.get(subcampo)) for item in (lista or []) if isinstance(item, dict)
                          and str(item.get(subcampo)) != str(alvo)})
    if not divergentes:
        return Resultado("ok", valor_esperado=str(alvo), origem=origem)
    return Resultado(_falha(regra), "Item da lista não bate com o período da apuração.", valor_esperado=str(alvo),
                     valor_encontrado=", ".join(divergentes), origem=origem)


def _op_zerado_em_mes_exige_justificativa(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    try:
        mes = int(ctx.competencia.split("-")[1])
    except (IndexError, ValueError):
        return Resultado("nao_verificado", "Competência inválida.")
    if mes not in p.get("meses", []):
        return Resultado("ok", "Não se aplica neste mês.")
    forma, erro_f = _ref_valor(ctx, p.get("refForma", {}))
    if erro_f:
        return Resultado("nao_verificado", erro_f)
    if str(forma) not in p.get("formaTributacaoEsperada", []):
        return Resultado("ok", "Não se aplica a este regime.")
    lista, erro_l = _ref_valor(ctx, p.get("refLista", {}))
    if erro_l:
        return Resultado("nao_verificado", erro_l)
    filtro = set(p.get("filtroCodigos", []))
    total = sum((_como_decimal(i.get("ctValor")) or Decimal("0")) for i in (lista or [])
               if isinstance(i, dict) and str(i.get("codTrib")) in filtro)
    if total:
        return Resultado("ok", valor_encontrado=str(total))
    return Resultado(_falha(regra), "IRPJ/CSLL zerado neste mês de apuração — exige justificativa (ex.: prejuízo fiscal).")


def _op_versao_menor_bloqueia(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    if ctx.versao_atual <= 1 or ctx.execucao_anterior_documentos is None:
        return Resultado("ok", "Primeira versão — nada a comparar.")
    ref = p.get("somaDe", {})
    atual_ctx = Contexto(empresa=ctx.empresa, empresa_regime=ctx.empresa_regime, competencia=ctx.competencia,
                         documentos=ctx.documentos)
    anterior_ctx = Contexto(empresa=ctx.empresa, empresa_regime=ctx.empresa_regime, competencia=ctx.competencia,
                            documentos=ctx.execucao_anterior_documentos)
    atual, _ = _somar(atual_ctx, ref)
    anterior, _ = _somar(anterior_ctx, ref)
    if atual is None or anterior is None:
        return Resultado("nao_verificado", "Sem valor para comparar com a versão anterior.")
    if anterior > 0 and atual <= anterior:
        return Resultado(_falha(regra), "Retificação com total igual, menor ou zerado em relação à versão anterior.",
                         valor_esperado=f"> {anterior}", valor_encontrado=str(atual),
                         orientacao="Exige aprovação do gestor para esta retificação.")
    return Resultado("ok", valor_esperado=f"> {anterior}", valor_encontrado=str(atual))


def _op_periodo_bate_competencia(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se uma data (dia/mês/ano) extraída do documento cai no mês esperado para a competência desta
    ocorrência — `deslocamentoMeses` (padrão 0) cobre o caso em que o documento é entregue N meses depois do
    período que ele apura (ex.: SPED Contribuições, entregue ~2 meses após a apuração)."""
    ref = p.get("ref", {})
    valor, erro = _ref_valor(ctx, ref)
    origem = f"{ref.get('documento')}.{ref.get('campo')} × competência da ocorrência"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    try:
        data = datetime.strptime(str(valor), "%d/%m/%Y")
    except ValueError:
        return Resultado("nao_verificado", "Data em formato não reconhecido.", origem=origem)
    esperado = mes_deslocado(ctx.competencia, p.get("deslocamentoMeses", 0))
    encontrado = f"{data.year:04d}-{data.month:02d}"
    if encontrado == esperado:
        return Resultado("ok", valor_esperado=esperado, valor_encontrado=encontrado, origem=origem)
    return Resultado(_falha(regra), "O período do documento não é o esperado para esta competência.",
                     valor_esperado=esperado, valor_encontrado=encontrado, origem=origem,
                     orientacao="Confira se não foi anexado o documento de outro mês.")


def _op_cnpj_bate_cadastro(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se o CNPJ lido do documento é da mesma empresa (raiz, 8 primeiros dígitos — ignora o sufixo
    de filial) cadastrada nesta ocorrência — pega o caso de anexar o documento de outra empresa por engano."""
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    origem = "CNPJ do documento × cadastro da empresa"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    raiz_doc = _so_digitos(str(valor))[:8]
    raiz_cad = _so_digitos(ctx.empresa_cnpj)[:8]
    if len(raiz_doc) < 8:
        return Resultado("nao_verificado", "CNPJ do documento ilegível.", valor_encontrado=str(valor), origem=origem)
    if len(raiz_cad) < 8:
        return Resultado("nao_verificado", "Empresa sem CNPJ cadastrado.", origem=origem)
    if raiz_doc == raiz_cad:
        return Resultado("ok", valor_esperado=raiz_cad, valor_encontrado=raiz_doc, origem=origem)
    return Resultado(_falha(regra), "O CNPJ do documento não é o desta empresa.",
                     valor_esperado=raiz_cad, valor_encontrado=raiz_doc, origem=origem,
                     orientacao="Confira se não foi anexado o documento de outra empresa.")


def _op_inscricao_bate_cadastro(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se a inscrição estadual lida do documento (ex.: comprovante de GIA-ST) é a cadastrada da
    empresa para a UF da regra (`parametros.uf`) — pega o caso de anexar o comprovante de outro estado ou de
    outra empresa por engano."""
    uf = p.get("uf", "")
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    origem = f"inscrição estadual ({uf}) × cadastro da empresa"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    cadastrada = _so_digitos(ctx.inscricoes_estaduais.get(uf, ""))
    lida = _so_digitos(str(valor))
    if not cadastrada:
        return Resultado("nao_verificado", f"Empresa sem inscrição estadual cadastrada para {uf}.", origem=origem,
                         orientacao="Cadastre a inscrição estadual em Utilitários › Cadastros.")
    if not lida:
        return Resultado("nao_verificado", "Inscrição do documento ilegível.", origem=origem)
    if lida == cadastrada:
        return Resultado("ok", valor_esperado=cadastrada, valor_encontrado=lida, origem=origem)
    return Resultado(_falha(regra), "A inscrição estadual do documento não é a desta empresa.",
                     valor_esperado=cadastrada, valor_encontrado=lida, origem=origem,
                     orientacao="Confira se não foi anexado o comprovante de outra empresa ou de outro estado.")


def _op_referencia_bate_competencia(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se uma referência "MM/AAAA" extraída do documento (ex.: comprovante de GIA-ST) é o mês
    cadastrado como competência desta ocorrência — mesma ideia de `periodo_bate_competencia`, mas pro formato
    "MM/AAAA" em vez de uma data completa."""
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    origem = f"{p.get('ref', {}).get('campo')} × competência da ocorrência"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    partes = str(valor).strip().split("/")
    if len(partes) != 2 or not (partes[0].isdigit() and partes[1].isdigit()):
        return Resultado("nao_verificado", "Referência em formato não reconhecido.", origem=origem)
    encontrado = f"{int(partes[1]):04d}-{int(partes[0]):02d}"
    esperado = mes_deslocado(ctx.competencia, p.get("deslocamentoMeses", 0))
    if encontrado == esperado:
        return Resultado("ok", valor_esperado=esperado, valor_encontrado=encontrado, origem=origem)
    return Resultado(_falha(regra), "A referência do documento não é a esperada para esta competência.",
                     valor_esperado=esperado, valor_encontrado=encontrado, origem=origem,
                     orientacao="Confira se não foi anexado o documento de outro mês.")


def _op_dentro_do_prazo_ocorrencia(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se a data de envio extraída do documento (ex.: data do protocolo de transmissão) está dentro
    do prazo interno desta própria ocorrência — diferente de `dentro_do_prazo`, que é específico do prazo do
    MIT (`gestao_mit_prazo`); aqui o limite já vem calculado pelo planejamento mensal, serve pra qualquer
    atividade."""
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    origem = "data de envio × prazo da ocorrência"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    if not ctx.prazo_ocorrencia:
        return Resultado("nao_verificado", "Ocorrência sem prazo calculado.", origem=origem)
    try:
        data = datetime.strptime(str(valor), "%d/%m/%Y").date()
    except ValueError:
        return Resultado("nao_verificado", "Data ilegível.", origem=origem)
    limite = date.fromisoformat(ctx.prazo_ocorrencia)
    if data <= limite:
        return Resultado("ok", valor_esperado=f"até {limite.isoformat()}", valor_encontrado=data.isoformat(), origem=origem)
    return Resultado(_falha(regra), "Enviado depois do prazo desta ocorrência.",
                     valor_esperado=f"até {limite.isoformat()}", valor_encontrado=data.isoformat(), origem=origem,
                     orientacao="Registre a justificativa do atraso com o gestor.")


def _op_cnpj_completo_bate_estabelecimento(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se o CNPJ completo lido do documento (com o sufixo de filial, ao contrário de
    `cnpj_bate_cadastro`, que só olha a raiz) é o cadastrado para o estabelecimento da regra
    (`parametros.apelido` — quando omitido, usa `ctx.estabelecimento_atual`, o da própria ocorrência, o que
    permite 1 modelo só cobrir vários estabelecimentos com o mesmo conjunto de regras) — pega o caso de
    anexar o recibo da matriz no lugar do de uma filial, ou vice-versa (ex.: SPED ICMS/IPI, um recibo por
    estabelecimento)."""
    apelido = p.get("apelido") or ctx.estabelecimento_atual
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    origem = f"CNPJ do documento × estabelecimento «{apelido}»"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    cadastrado = _so_digitos(ctx.estabelecimentos.get(apelido.lower(), ""))
    lido = _so_digitos(str(valor))
    if not cadastrado:
        return Resultado("nao_verificado", f"Nenhum estabelecimento «{apelido}» cadastrado para esta empresa.",
                         origem=origem, orientacao="Cadastre o estabelecimento em Utilitários › Cadastros.")
    if not lido:
        return Resultado("nao_verificado", "CNPJ do documento ilegível.", origem=origem)
    if lido == cadastrado:
        return Resultado("ok", valor_esperado=cadastrado, valor_encontrado=lido, origem=origem)
    return Resultado(_falha(regra), "O CNPJ do documento não é o deste estabelecimento.",
                     valor_esperado=cadastrado, valor_encontrado=lido, origem=origem,
                     orientacao="Confira se não foi anexado o recibo de outro estabelecimento.")


_PADRAO_VALOR_BRL = re.compile(r"R\$\s*([\d.]+,\d{2})")


def _valor_brl(txt: str) -> Decimal | None:
    try:
        return Decimal(txt.replace(".", "").replace(",", "."))
    except InvalidOperation:
        return None


def _fmt_brl(valor: Decimal) -> str:
    inteiro, _, centavos = f"{valor:.2f}".partition(".")
    sinal, inteiro = ("-", inteiro[1:]) if inteiro.startswith("-") else ("", inteiro)
    grupos = []
    while len(inteiro) > 3:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    grupos.insert(0, inteiro)
    return f"{sinal}{'.'.join(grupos)},{centavos}"


def _bate_apuracao_focco(regra: GestaoRegraValidacao, p: dict, ctx: Contexto, *, imposto: str,
                         fonte: dict[str, dict[str, float]], ordem_documento: tuple[str, ...]) -> Resultado:
    """Confere se um quadro de apuração do recibo (débito, crédito, a recolher, saldo credor — na ordem em
    que aparecem no documento, que muda entre ICMS e IPI) bate com o livro recalculado do Focco para o
    estabelecimento da regra (`parametros.apelido` — quando omitido, usa `ctx.estabelecimento_atual`) — pega
    tanto um valor digitado errado quanto um SPED entregue "sem movimento" quando a empresa teve movimento
    real."""
    apelido = p.get("apelido") or ctx.estabelecimento_atual
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    origem = f"apuração do {imposto} do recibo × apuração calculada do Focco ({apelido})"
    if erro:
        return Resultado("nao_verificado", f"[{imposto}] {erro}", origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", f"[{imposto}] Campo não lido.", origem=origem)
    achados = [_valor_brl(m) for m in _PADRAO_VALOR_BRL.findall(str(valor))]
    achados = [v for v in achados if v is not None]
    if len(achados) < 4:
        return Resultado("nao_verificado", f"[{imposto}] Não foi possível ler os 4 valores do quadro de apuração.",
                         origem=origem)
    encontrado_bruto = dict(zip(ordem_documento, achados[:4]))
    focco = fonte.get(apelido.lower())
    if focco is None:
        return Resultado("nao_verificado",
                         f"[{imposto}] Sem apuração do Focco disponível para «{apelido}» nesta competência.",
                         origem=origem)
    tolerancia = _como_decimal(p.get("tolerancia", "0.01")) or Decimal("0.01")
    rotulos = {"debito": "débito", "credito": "crédito", "recolher": "a recolher", "saldo_credor": "saldo credor"}
    esperado = {rotulos[k]: Decimal(str(focco[k])) for k in rotulos}
    encontrado = {rotulos[k]: encontrado_bruto[k] for k in rotulos}
    divergentes = [nome for nome in esperado if abs(esperado[nome] - encontrado[nome]) > tolerancia]
    valor_esperado = " | ".join(f"{n}: R$ {_fmt_brl(esperado[n])}" for n in esperado)
    valor_encontrado = " | ".join(f"{n}: R$ {_fmt_brl(encontrado[n])}" for n in encontrado)
    if not divergentes:
        return Resultado("ok", f"[{imposto}] Apuração bate com o Focco.",
                         valor_esperado=valor_esperado, valor_encontrado=valor_encontrado, origem=origem)
    return Resultado(_falha(regra), f"[{imposto}] Divergência entre o recibo e o Focco em: {', '.join(divergentes)}.",
                     valor_esperado=valor_esperado, valor_encontrado=valor_encontrado, origem=origem,
                     orientacao="Confira se houve lançamento após a geração do SPED ou se o recibo é de outro período.")


def _op_apuracao_icms_bate_focco(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    return _bate_apuracao_focco(regra, p, ctx, imposto="ICMS", fonte=ctx.apuracao_icms_focco,
                                ordem_documento=("debito", "credito", "recolher", "saldo_credor"))


def _op_apuracao_ipi_bate_focco(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    return _bate_apuracao_focco(regra, p, ctx, imposto="IPI", fonte=ctx.apuracao_ipi_focco,
                                ordem_documento=("debito", "credito", "saldo_credor", "recolher"))


def _op_sem_movimento_coerente(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere a coerência entre a flag "sem movimento" do MIT e a presença de débito em qualquer tributo
    (`parametros.listas`, cada uma uma `listaRef`) — nunca presume: flag não lida vira NÃO VERIFICADO."""
    sem_mov, erro = _ref_valor(ctx, p.get("ref", {}))
    if erro:
        return Resultado("nao_verificado", erro)
    if sem_mov in (None, ""):
        return Resultado("nao_verificado", "Campo «sem movimento» não lido.")
    tem_debito = False
    for lista_ref in p.get("listas", []):
        lista, erro_l = _ref_valor(ctx, lista_ref)
        if not erro_l and lista:
            tem_debito = True
            break
    declarado_sem_mov = str(sem_mov).strip().lower() in ("true", "1", "sim")
    if declarado_sem_mov and tem_debito:
        return Resultado("erro", "Declarado sem movimento mas há débito apurado no período.",
                         valor_esperado="sem débitos", valor_encontrado="há débito")
    if not declarado_sem_mov and not tem_debito:
        return Resultado("alerta", "Declarado com movimento mas nenhum débito foi encontrado — confira.",
                         valor_esperado="algum débito", valor_encontrado="nenhum débito")
    return Resultado("ok")


def _codigo_esperado(ctx: Contexto, tributo: str) -> str | None:
    param = ctx.parametrizacao_tributaria or {}
    if tributo in ("IRPJ", "CSLL"):
        tl = param.get("tributacaoLucro", "")
        momento = ("ajuste_anual" if ctx.competencia[5:7] == "12" else "estimativa_mensal") if tl == "1" else ""
        enquadramento = param.get("enquadramento", "") if tl in ("1", "2") else ""
        chave = (tributo, tl, enquadramento, momento, "")
    else:
        chave = (tributo, "", "", "", param.get("regimePisCofins", ""))
    return ctx.codigos_receita.get(chave)


def _op_codigo_receita_bate_parametrizacao(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Checagem secundária do MIT: o código de receita declarado nos débitos de um tributo
    (`parametros.tributo`) bate com o esperado pela parametrização tributária vigente da empresa (regime ×
    enquadramento × momento de apuração, dezembro = ajuste anual) — nunca falha sozinha por falta de
    parametrização/catálogo, sempre NÃO VERIFICADO. Só vale a partir de jan/2025 (fora disso é DCTF)."""
    tributo = p.get("tributo", "")
    origem = f"código de receita × parametrização ({tributo})"
    if ctx.competencia < "2025-01":
        return Resultado("nao_verificado", "Checagem de código de receita vale a partir de jan/2025.", origem=origem)
    if ctx.parametrizacao_tributaria is None:
        return Resultado("alerta", "Empresa sem parametrização tributária cadastrada para o exercício.", origem=origem)
    lista, erro = _ref_valor(ctx, p.get("listaRef", {}))
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    itens = [item for item in (lista or []) if isinstance(item, dict)]
    if not itens:
        return Resultado("nao_verificado", f"Nenhum débito de {tributo} na apuração — confirme se era esperado.",
                         origem=origem)

    esperado = ctx.excecoes_codigo_receita.get(tributo) or _codigo_esperado(ctx, tributo)
    if esperado is None:
        return Resultado("nao_verificado", "Sem código de receita parametrizado para esta combinação.", origem=origem)

    subcampo_cod, subcampo_val = p.get("subcampoCodigo", ""), p.get("subcampoValor", "")
    codigos = {str(item.get(subcampo_cod)) for item in itens}
    rotulo_esperado = _rotular_codigo(ctx, "codTrib", esperado)
    if len(itens) > 1 or len(codigos) > 1:
        return Resultado(_falha(regra), f"Duplicidade de débito de {tributo}.", valor_esperado=rotulo_esperado,
                         valor_encontrado=", ".join(_rotular_codigo(ctx, "codTrib", c) for c in sorted(codigos)), origem=origem)
    encontrado = codigos.pop()
    valor_declarado = itens[0].get(subcampo_val, "")
    rotulo_encontrado = _rotular_codigo(ctx, "codTrib", encontrado)
    if encontrado == esperado:
        return Resultado("ok", valor_esperado=rotulo_esperado, valor_encontrado=f"{rotulo_encontrado} — {valor_declarado}", origem=origem)
    if encontrado in ctx.codigos_receita_por_tributo.get(tributo, set()):
        return Resultado("erro", "Código de receita incompatível com o regime/enquadramento/forma de apuração.",
                         valor_esperado=rotulo_esperado, valor_encontrado=rotulo_encontrado, origem=origem,
                         orientacao="Confira o regime cadastrado da empresa ou o código usado na apuração.")
    return Resultado("alerta", "Código de receita não parametrizado.", valor_esperado=rotulo_esperado,
                     valor_encontrado=rotulo_encontrado, origem=origem,
                     orientacao="Cadastre este código em Catálogo › Códigos de receita, se for válido.")


def _op_faturamento_bate_enquadramento(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se o enquadramento no Lucro Real (parametrização tributária) é coerente com a receita bruta
    do ano-calendário ANTERIOR lida do Focco (Lei 9.718/98, art. 14: obrigatório acima do limite do
    Presumido, hoje R$ 78 milhões/ano — `parametros.limitePresumido` sobrescreve). Nunca falha sozinha por
    falta de dado: Focco indisponível ou sem parametrização cadastrada viram NÃO VERIFICADO/ALERTA, não erro."""
    origem = "faturamento do ano anterior (Focco) × enquadramento tributário"
    if ctx.faturamento_ano_anterior is None:
        return Resultado("nao_verificado", "Faturamento do ano anterior indisponível no Focco.", origem=origem)
    if ctx.parametrizacao_tributaria is None:
        return Resultado("alerta", "Empresa sem parametrização tributária cadastrada para o exercício.", origem=origem)
    limite = Decimal(str(p.get("limitePresumido", 78_000_000)))
    faturamento = Decimal(str(ctx.faturamento_ano_anterior))
    acima_do_limite = faturamento > limite
    tributacao = ctx.parametrizacao_tributaria.get("tributacaoLucro", "")
    enquadramento = ctx.parametrizacao_tributaria.get("enquadramento", "")
    no_real = tributacao in ("1", "2")
    valor_encontrado = f"R$ {faturamento:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")
    valor_esperado = f"até R$ {limite:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")
    if acima_do_limite and not no_real:
        return Resultado("erro", "Faturamento do ano anterior passou do limite do Presumido, mas a empresa não "
                         "está parametrizada em Lucro Real.", valor_esperado=valor_esperado,
                         valor_encontrado=valor_encontrado, origem=origem,
                         orientacao="Confira o enquadramento em Cadastros › Empresa › Parametrização tributária.")
    if acima_do_limite and enquadramento != "obrigatorio":
        return Resultado("erro", "Faturamento do ano anterior passou do limite do Presumido — enquadramento "
                         "deveria ser obrigatório, não opção.", valor_esperado=valor_esperado,
                         valor_encontrado=valor_encontrado, origem=origem)
    if not acima_do_limite and no_real and enquadramento == "obrigatorio":
        return Resultado("alerta", "Faturamento do ano anterior não obrigaria Lucro Real — confirme se o "
                         "enquadramento ainda é por opção.", valor_esperado=valor_esperado,
                         valor_encontrado=valor_encontrado, origem=origem)
    return Resultado("ok", valor_esperado=valor_esperado, valor_encontrado=valor_encontrado, origem=origem)


def _op_debito_bate_apuracao_pis_cofins(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se o débito de PIS ou COFINS declarado no documento (`parametros.tributo`) é coerente com o
    valor a recolher apurado no Focco (réplica do relatório "Apuração PIS/COFINS") para o mesmo mês: dando a
    recolher, tem que haver débito; não dando, não precisa. O valor também é comparado, mas só como ALERTA —
    a apuração do Focco não cobre ajustes feitos só dentro do próprio SPED Contribuições. Aceita uma lista de
    débitos (`parametros.listaRef`, somada por `subcampoValor` — caso do MIT), um valor único já extraído
    (`parametros.ref`) ou uma lista de valores únicos somados (`parametros.refs` — caso do recibo do SPED
    Contribuições: o recibo sempre traz as duas seções de regime, não-cumulativo e cumulativo, e só uma delas
    vem preenchida — somar as duas pega a que valer, sem precisar saber de antemão qual regime a empresa usa)."""
    tributo = p.get("tributo", "")
    origem = f"apuração PIS/COFINS (Focco) × débito declarado ({tributo})"
    if ctx.apuracao_pis_cofins is None:
        return Resultado("nao_verificado", "Apuração de PIS/COFINS indisponível no Focco.", origem=origem)
    recolher = Decimal(str(ctx.apuracao_pis_cofins.get(tributo, 0)))
    if "listaRef" in p:
        lista, erro = _ref_valor(ctx, p.get("listaRef", {}))
        if erro:
            return Resultado("nao_verificado", erro, origem=origem)
        itens = [item for item in (lista or []) if isinstance(item, dict)]
        subcampo_val = p.get("subcampoValor", "")
        declarado = sum((_como_decimal(item.get(subcampo_val)) or Decimal("0")) for item in itens)
        tem_debito = bool(itens)
    elif "refs" in p:
        declarado = Decimal("0")
        for ref_spec in p.get("refs", []):
            valor, erro = _ref_valor(ctx, ref_spec)
            if erro:
                return Resultado("nao_verificado", erro, origem=origem)
            if valor not in (None, ""):
                declarado += _como_decimal(valor) or Decimal("0")
        tem_debito = declarado > 0
    else:
        valor, erro = _ref_valor(ctx, p.get("ref", {}))
        if erro:
            return Resultado("nao_verificado", erro, origem=origem)
        if valor in (None, ""):
            return Resultado("nao_verificado", "Campo não lido.", origem=origem)
        declarado = _como_decimal(valor) or Decimal("0")
        tem_debito = declarado > 0
    valor_esperado, valor_encontrado = f"R$ {_fmt_brl(recolher)}", f"R$ {_fmt_brl(declarado)}"
    if recolher > 0 and not tem_debito:
        return Resultado("erro", f"Há valor a recolher de {tributo} apurado no Focco, mas o documento não declara débito.",
                         valor_esperado=valor_esperado, valor_encontrado="sem débito", origem=origem,
                         orientacao="Confira a apuração do SPED Contribuições — pode faltar lançar o débito.")
    if recolher <= 0 and tem_debito:
        return Resultado("alerta", f"O documento declara débito de {tributo}, mas a apuração do Focco não aponta valor a recolher — confira.",
                         valor_esperado="sem débito", valor_encontrado=valor_encontrado, origem=origem)
    if recolher <= 0 and not tem_debito:
        return Resultado("ok", valor_esperado=valor_esperado, valor_encontrado=valor_encontrado, origem=origem)
    tolerancia = _como_decimal(p.get("tolerancia", "3")) or Decimal("3")
    if abs(recolher - declarado) <= tolerancia:
        return Resultado("ok", valor_esperado=valor_esperado, valor_encontrado=valor_encontrado, origem=origem)
    return Resultado("alerta", f"Valor do débito de {tributo} diverge do apurado no SPED Contribuições (Focco).",
                     valor_esperado=valor_esperado, valor_encontrado=valor_encontrado, origem=origem,
                     orientacao="Pode ser ajuste feito só dentro do SPED Contribuições — confira antes de considerar erro.")


def _op_resultado_periodo_coerente(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se o resultado do período informado manualmente (lucro/prejuízo de IRPJ ou de CSLL — este
    sistema não lê o LALUR/LACS do Focco) é coerente com a presença de débito do tributo no MIT."""
    tributo = p.get("tributo", "")
    origem = f"resultado do período × débito do MIT ({tributo})"
    resultado_periodo = (ctx.resultado_irpj if tributo == "IRPJ" else ctx.resultado_csll).strip().lower()
    if not resultado_periodo:
        return Resultado("nao_verificado", f"Resultado do período ({tributo}) não informado ao rodar a validação.", origem=origem)
    lista, erro = _ref_valor(ctx, p.get("listaRef", {}))
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    tem_debito = bool([item for item in (lista or []) if isinstance(item, dict)])
    if resultado_periodo == "prejuizo" and tem_debito:
        return Resultado("erro", f"Prejuízo informado para {tributo}, mas o MIT declara débito.",
                         valor_esperado="sem débito", valor_encontrado="há débito", origem=origem,
                         orientacao="Confira se o período realmente teve prejuízo ou se o débito está certo.")
    if resultado_periodo == "lucro" and not tem_debito:
        return Resultado("alerta", f"Lucro informado para {tributo}, mas o MIT não declara débito — confira enquadramento/isenção.",
                         valor_esperado="há débito", valor_encontrado="sem débito", origem=origem)
    return Resultado("ok", valor_esperado=resultado_periodo, valor_encontrado=resultado_periodo, origem=origem)


def _op_exigir_motivo_retificacao(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Só é retificação de verdade quando a ocorrência já foi concluída alguma vez antes (`ctx.ja_concluida`)
    — rodar a validação várias vezes seguidas ainda pendente (testando, ajustando anexo) não conta, mesmo que
    a versão suba a cada tentativa."""
    if not ctx.ja_concluida:
        return Resultado("ok", "Ainda não foi concluída — não é retificação.")
    if ctx.motivo_retificacao.strip():
        return Resultado("ok", valor_encontrado=ctx.motivo_retificacao)
    return Resultado(_falha(regra), "Retificação sem motivo registrado.",
                     orientacao="Informe o motivo da retificação ao rodar a validação de novo.")


def _op_receita_bate_focco(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se a receita bruta declarada no documento (ex.: "Receita Bruta Auferida" do PGDAS-D/Simples
    Nacional, `parametros.ref`) bate com a receita bruta de vendas apurada no Focco (`ctx.faturamento_mes`)
    para o mês da própria competência — severidade normalmente "alerta": o Focco cobre produto/revenda/
    serviço/industrialização/frete, mas pode não cobrir toda receita que compõe a base do Simples (ex.: uma
    receita financeira ou de outra natureza lançada fora da nota de saída)."""
    origem = "Receita Bruta Auferida (documento) × faturamento apurado no Focco"
    if ctx.faturamento_mes is None:
        return Resultado("nao_verificado", "Faturamento indisponível no Focco.", origem=origem)
    valor, erro = _ref_valor(ctx, p.get("ref", {}))
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    declarado = _como_decimal(valor)
    if declarado is None:
        return Resultado("nao_verificado", "Valor em formato não reconhecido.", origem=origem)
    apurado = Decimal(str(ctx.faturamento_mes))
    valor_esperado, valor_encontrado = f"R$ {_fmt_brl(apurado)}", f"R$ {_fmt_brl(declarado)}"
    tolerancia = _como_decimal(p.get("tolerancia", "1")) or Decimal("1")
    if abs(apurado - declarado) <= tolerancia:
        return Resultado("ok", valor_esperado=valor_esperado, valor_encontrado=valor_encontrado, origem=origem)
    return Resultado(_falha(regra), "A receita bruta declarada diverge do faturamento apurado no Focco.",
                     valor_esperado=valor_esperado, valor_encontrado=valor_encontrado, origem=origem,
                     orientacao="Confira se o Focco cobre toda a receita que compõe a base do Simples antes de considerar erro.")


def _op_campo_contem_texto(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    """Confere se um campo de texto livre (ex.: um quadro com vários itens, capturado por `captura="area"`)
    contém um trecho esperado (`parametros.contem`, comparado sem acento/caixa) — pensado para listas cujo
    conteúdo varia de um mês para o outro sem que isso seja necessariamente um problema (ex.: "Identificação
    da apuração de débitos" do recibo da DCTFWeb, onde a ausência de um item pode ser falha de leitura do PDF
    ou simplesmente não ter havido débito daquele tipo no período — por isso a regra é sempre severidade
    "alerta", nunca "erro": confirma ou não procede, mas não bloqueia sozinha)."""
    ref = p.get("ref", {})
    esperado = p.get("contem", "")
    valor, erro = _ref_valor(ctx, ref)
    origem = f"{ref.get('documento')}.{ref.get('campo')}"
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    if valor in (None, ""):
        return Resultado("nao_verificado", "Campo não lido.", origem=origem)
    if esperado.strip().lower() in str(valor).strip().lower():
        return Resultado("ok", valor_esperado=esperado, valor_encontrado=_valor_out(ref, valor), origem=origem)
    return Resultado(_falha(regra), f"Não encontrei «{esperado}» na lista — pode ser que esta competência "
                     "realmente não tenha esse débito, ou falha na leitura do documento.",
                     valor_esperado=esperado, valor_encontrado=_valor_out(ref, valor), origem=origem,
                     orientacao="Confira manualmente se procede.")


_OPERACOES: dict[str, Callable[[GestaoRegraValidacao, dict, Contexto], Resultado]] = {
    "arquivo_presente": _op_arquivo_presente,
    "campo_presente": _op_campo_presente,
    "campos_iguais": _op_campos_iguais,
    "soma_igual": _op_soma_igual,
    "campo_em_tabela": _op_campo_em_tabela,
    "campo_igual_cadastro": _op_campo_igual_cadastro,
    "dentro_do_prazo": _op_dentro_do_prazo,
    "comparacao_historica": _op_comparacao_historica,
    "hash_duplicado": _op_hash_duplicado,
    "manual_necessario": _op_manual_necessario,
    "sem_movimento_informativo": _op_sem_movimento_informativo,
    "sem_repeticao": _op_sem_repeticao,
    "subcampo_igual_a_campo": _op_subcampo_igual_a_campo,
    "zerado_em_mes_exige_justificativa": _op_zerado_em_mes_exige_justificativa,
    "versao_menor_bloqueia": _op_versao_menor_bloqueia,
    "exigir_motivo_retificacao": _op_exigir_motivo_retificacao,
    "periodo_bate_competencia": _op_periodo_bate_competencia,
    "cnpj_bate_cadastro": _op_cnpj_bate_cadastro,
    "inscricao_bate_cadastro": _op_inscricao_bate_cadastro,
    "referencia_bate_competencia": _op_referencia_bate_competencia,
    "dentro_do_prazo_ocorrencia": _op_dentro_do_prazo_ocorrencia,
    "cnpj_completo_bate_estabelecimento": _op_cnpj_completo_bate_estabelecimento,
    "apuracao_icms_bate_focco": _op_apuracao_icms_bate_focco,
    "apuracao_ipi_bate_focco": _op_apuracao_ipi_bate_focco,
    "sem_movimento_coerente": _op_sem_movimento_coerente,
    "codigo_receita_bate_parametrizacao": _op_codigo_receita_bate_parametrizacao,
    "faturamento_bate_enquadramento": _op_faturamento_bate_enquadramento,
    "debito_bate_apuracao_pis_cofins": _op_debito_bate_apuracao_pis_cofins,
    "resultado_periodo_coerente": _op_resultado_periodo_coerente,
    "campo_contem_texto": _op_campo_contem_texto,
    "receita_bate_focco": _op_receita_bate_focco,
}


def avaliar_regra(regra: GestaoRegraValidacao, ctx: Contexto) -> Resultado:
    parametros = json.loads(regra.parametros_json or "{}")
    fn = _OPERACOES.get(regra.operacao)
    if fn is None:
        return Resultado("nao_verificado", f"Operação «{regra.operacao}» desconhecida.")
    return fn(regra, parametros, ctx)


def resultado_geral(itens: list[tuple[GestaoRegraValidacao, Resultado]]) -> str:
    if any(r.status == "erro" for _, r in itens):
        return "reprovado"
    if any(r.status in ("alerta", "nao_verificado") for _, r in itens):
        return "aprovado_ressalva"
    return "aprovado"
