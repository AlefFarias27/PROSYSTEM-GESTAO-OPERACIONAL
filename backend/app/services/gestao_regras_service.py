"""Motor de regras de validação (Fase 6, genérico, sem acesso a banco — só funções puras sobre um
`Contexto` já montado por `gestao_validacao_service.py`). Cada `GestaoRegraValidacao.operacao` é uma destas
funções; `parametros_json` dá os campos envolvidos (por `{"documento": codigo_tipo_documento, "campo": nome
logico}`), que vêm dos campos extraídos pelo motor de extração (`gestao_extracao_service.py`).

O MIT usa estas operações para suas ~30 verificações (A1–F4), mas nenhuma delas é específica do MIT — uma
atividade fiscal nova só precisa de um novo conjunto de `GestaoRegraValidacao` reaproveitando o catálogo
abaixo (`_OPERACOES`), salvo necessidade real de uma operação genuinamente nova.

Status nunca é presumido: campo ausente, documento não anexado ou configuração sem dado de comparação (ex.:
sem mapeamento de conta no `gestao_mit_conta_tributo`) sempre viram `nao_verificado`, nunca `ok`.
"""
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

from app.models.gestao_validacao import GestaoRegraValidacao


@dataclass
class Contexto:
    empresa: str
    empresa_regime: str | None
    competencia: str
    documentos: dict[str, dict[str, Any]] = field(default_factory=dict)
    erros_documento: dict[str, str] = field(default_factory=dict)
    hash_duplicado_em: dict[str, str] = field(default_factory=dict)  # tipo_documento_codigo -> "onde mais apareceu"
    codigos: dict[tuple[str, str], dict[str, str]] = field(default_factory=dict)  # (campo, codigo) -> {significado, regimeRelacionado}
    conta_tributo: dict[tuple[str, str], str] = field(default_factory=dict)  # (empresa_ou_vazia, tributo) -> conta
    saldo_conta: Callable[[str], Decimal | None] = lambda conta: None
    prazo: dict[str, int | None] | None = None
    execucoes_mesmo_ano: list[dict[str, Any]] = field(default_factory=list)  # [{"competencia", "documentos"}]
    execucao_anterior_documentos: dict[str, dict[str, Any]] | None = None
    motivo_retificacao: str = ""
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
    if not ctx.empresa_regime:
        return Resultado("nao_verificado", "Empresa sem regime tributário cadastrado.", origem=origem)
    if esperado == ctx.empresa_regime:
        return Resultado("ok", valor_esperado=esperado, valor_encontrado=ctx.empresa_regime, origem=origem)
    return Resultado(_falha(regra), "O regime da apuração diverge do cadastro da empresa.",
                     valor_esperado=esperado, valor_encontrado=ctx.empresa_regime, origem=origem,
                     orientacao="Confira o regime tributário cadastrado da empresa ou o código informado na apuração.")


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


def _op_cruzamento_fechamento(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    tributo = p.get("tributo", "")
    conta = ctx.conta_tributo.get((ctx.empresa, tributo)) or ctx.conta_tributo.get(("", tributo))
    origem = f"{tributo} × fechamento do balancete"
    if not conta:
        return Resultado("nao_verificado", f"Sem conta mapeada para «{tributo}».", origem=origem,
                         orientacao="Cadastre o mapeamento em Utilitários › Validações › Conta × tributo.")
    soma, erro = _somar(ctx, p.get("somaDe", {}))
    if erro:
        return Resultado("nao_verificado", erro, origem=origem)
    saldo = ctx.saldo_conta(conta)
    if soma is None or saldo is None:
        return Resultado("nao_verificado", "Sem saldo apurado no fechamento para esta conta/competência.", origem=origem)
    tolerancia = _como_decimal(p.get("tolerancia", "0")) or Decimal("0")
    if abs(soma - saldo) <= tolerancia:
        return Resultado("ok", valor_esperado=str(soma), valor_encontrado=str(saldo), origem=origem)
    return Resultado(_falha(regra), "O valor do MIT diverge do saldo da conta no fechamento.",
                     valor_esperado=str(soma), valor_encontrado=str(saldo), origem=origem,
                     orientacao=f"Confira a conta {conta} no fechamento do balancete.")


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


def _op_exigir_motivo_retificacao(regra: GestaoRegraValidacao, p: dict, ctx: Contexto) -> Resultado:
    if ctx.versao_atual <= 1:
        return Resultado("ok", "Primeira versão — não é retificação.")
    if ctx.motivo_retificacao.strip():
        return Resultado("ok", valor_encontrado=ctx.motivo_retificacao)
    return Resultado(_falha(regra), "Retificação sem motivo registrado.",
                     orientacao="Informe o motivo da retificação ao rodar a validação de novo.")


_OPERACOES: dict[str, Callable[[GestaoRegraValidacao, dict, Contexto], Resultado]] = {
    "arquivo_presente": _op_arquivo_presente,
    "campo_presente": _op_campo_presente,
    "campos_iguais": _op_campos_iguais,
    "soma_igual": _op_soma_igual,
    "campo_em_tabela": _op_campo_em_tabela,
    "campo_igual_cadastro": _op_campo_igual_cadastro,
    "dentro_do_prazo": _op_dentro_do_prazo,
    "comparacao_historica": _op_comparacao_historica,
    "cruzamento_fechamento": _op_cruzamento_fechamento,
    "hash_duplicado": _op_hash_duplicado,
    "manual_necessario": _op_manual_necessario,
    "sem_movimento_informativo": _op_sem_movimento_informativo,
    "sem_repeticao": _op_sem_repeticao,
    "subcampo_igual_a_campo": _op_subcampo_igual_a_campo,
    "zerado_em_mes_exige_justificativa": _op_zerado_em_mes_exige_justificativa,
    "versao_menor_bloqueia": _op_versao_menor_bloqueia,
    "exigir_motivo_retificacao": _op_exigir_motivo_retificacao,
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
