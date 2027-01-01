"""Motor de extração (Fase 6, genérico): dado um tipo de documento (+ seus campos configurados) e os bytes
de um arquivo, devolve os campos extraídos num dict. Nunca lança por "não achei o campo" — ausência vira
`None` (o motor de regras trata como NÃO VERIFICADO); só lança `ErroExtracao` quando o ARQUIVO em si é
ilegível (XML malformado, PDF corrompido ou sem texto), caso em que a validação inteira vira NÃO VERIFICADO
com uma mensagem clara, sem travar (exigência do pedido do MIT).

XML via `defusedxml` (entidades externas desativadas — nunca o parser `xml` puro da stdlib). PDF via
`pdfplumber`, em duas camadas:
1. **Posição** (`extract_words`, coordenadas x/y — tentada primeiro, é a mais confiável): localiza as
   palavras do rótulo mesmo dispersas no layout (lado a lado OU empilhadas na mesma coluna — comum em
   PDFs de "imprimir página" de um sistema web, com layout em colunas/grid; foi o caso real do PDF do MIT:
   "CNPJ:" e "PERÍODO DA APURAÇÃO:" lado a lado, valores na linha de baixo, também lado a lado; "Total" numa
   linha e "Apurado:" na linha seguinte, mesma coluna), depois busca o valor na mesma linha (lado indicado
   por `captura`) ou, se não achar, na linha imediatamente abaixo, dentro da mesma faixa horizontal.
2. Texto corrido da página (`extract_text`), rótulo e janela de captura por regex — usado só quando a
   camada 1 não acha nada (ex. PDF sem coordenadas úteis). Tolerante a quebra de linha no meio do rótulo
   (comum em PDFs de card/caixa estreita) — o rótulo casa mesmo partido em "Total\\nApurado:".

Além da extração em si, este módulo também serve o **mapeador visual** (Catálogo › Documentos e
validação › "Mapear no documento de exemplo"): `palavras_por_pagina`/`arvore_xml` devolvem a estrutura de
um documento de exemplo para o frontend desenhar (overlay de palavras num PDF, árvore clicável num XML), e
`sugerir_rotulo` resolve o problema inverso da extração a partir da seleção do usuário: clique/arrasto numa
linha só (o VALOR foi selecionado) acha o rótulo mais plausível perto dele, por heurística de "célula" e
lacuna horizontal; arrasto sobre várias linhas (um "quadro" com rótulo + valor juntos) é determinístico —
a 1ª linha selecionada tem que terminar em ":", vira o rótulo, e a área do valor fica salva como
deslocamento relativo à posição dele, sem tolerância de distância.
"""
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from io import BytesIO
from types import SimpleNamespace
from typing import Any

import pdfplumber
from defusedxml import ElementTree as DefusedET

from app.models.gestao_validacao import GestaoTipoDocumentoCampo


class ErroExtracao(ValueError):
    """Arquivo ilegível (formato inesperado/corrompido) — nunca trava a validação inteira."""


def _texto_para_decimal(txt: str) -> Decimal | None:
    txt = (txt or "").strip()
    if not txt:
        return None
    # "1.234,56" (pt-BR, com milhar) vira "1234.56"; "4163.31" (já no padrão do XML, sem vírgula) fica como está.
    if "," in txt:
        txt = txt.replace(".", "").replace(",", ".")
    try:
        return Decimal(txt)
    except InvalidOperation:
        return None


def _texto_para_data_br(txt: str) -> str:
    """Normaliza uma data/datetime ISO (ex. "2026-12-01T17:47:45.303", comum em XML fiscal) para
    "dd/mm/aaaa" — mesmo formato que o regex de PDF já extrai, para as duas fontes caírem na mesma regra
    de validação (`dentro_do_prazo_ocorrencia`, `periodo_bate_competencia`). Já em dd/mm/aaaa, fica como está."""
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", txt):
        return txt
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", txt)
    return f"{m.group(3)}/{m.group(2)}/{m.group(1)}" if m else txt


_MESES_PT = {
    "janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
    "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
}


def _texto_para_data_mes_extenso(txt: str) -> str:
    """"Setembro/2026" (mês por extenso, comum em PDF de sistema web que só mostra mês/ano) → "01/09/2026"
    (dia fixo, só mês/ano importam) — mesmo reaproveitamento de `periodo_bate_competencia` que a derivação
    `"periodo:"` do JSON já faz. Texto que não bate o padrão (rótulo não achado, mês não reconhecido) fica
    como está — motor de regras trata como data em formato não reconhecido, vira NÃO VERIFICADO."""
    m = re.match(r"([A-Za-zÀ-ÿ]+)\s*/\s*(\d{4})", txt)
    if not m:
        return txt
    nome = unicodedata.normalize("NFKD", m.group(1)).encode("ascii", "ignore").decode().lower()
    mes = _MESES_PT.get(nome)
    return f"01/{mes:02d}/{m.group(2)}" if mes else txt


def _converter(bruto: str | None, tipo_dado: str) -> Any:
    if bruto is None:
        return None
    bruto = bruto.strip()
    if not bruto:
        return None
    if tipo_dado == "decimal":
        return _texto_para_decimal(bruto)
    if tipo_dado == "data_aaaammdd":
        return _texto_para_data_br(bruto)
    if tipo_dado == "data_mes_extenso":
        return _texto_para_data_mes_extenso(bruto)
    return bruto


def _remover_namespaces(raiz):
    """XML fiscal (eSocial/REINF, NFe etc.) quase sempre declara um namespace default no elemento raiz —
    sem isso, `Element.find()`/`findall()` com um xpath "limpo" (ex. "ideContri/nrInsc") não acha nada,
    porque a tag real fica "{uri}nrInsc". Resolvido de uma vez aqui (em vez de pedir Clark notation em
    cada xpath cadastrado) removendo o prefixo de namespace de toda a árvore logo após o parse."""
    for el in raiz.iter():
        if isinstance(el.tag, str) and el.tag.startswith("{"):
            el.tag = el.tag.split("}", 1)[1]
    return raiz


# ---------------------------------------------------------------- xml ----
def extrair_xml(conteudo: bytes, campos: list[GestaoTipoDocumentoCampo]) -> dict[str, Any]:
    try:
        raiz = _remover_namespaces(DefusedET.fromstring(conteudo))
    except Exception as exc:
        raise ErroExtracao(f"XML inválido ou corrompido: {exc}") from exc
    saida: dict[str, Any] = {}
    for c in campos:
        if c.tipo_dado == "lista_decimal" and c.repeticao_xpath:
            valores: list[Decimal] = []
            for item in raiz.findall(c.repeticao_xpath):
                sub = item.find(c.xpath) if c.xpath else None
                v = _texto_para_decimal(sub.text) if sub is not None and sub.text else None
                if v is not None:
                    valores.append(v)
            saida[c.campo] = valores
            continue
        if c.tipo_dado == "lista_registros" and c.repeticao_xpath:
            # Cada item repetido (ex. DebitosApurados/DebitoApurado) vira um dict com todos os seus filhos
            # diretos — permite checar/filtrar por um subcampo (ex. codTrib) além de somar outro (ex. ctValor).
            saida[c.campo] = [
                {filho.tag: (filho.text or "").strip() for filho in item} for item in raiz.findall(c.repeticao_xpath)
            ]
            continue
        no = raiz.find(c.xpath) if c.xpath else None
        saida[c.campo] = _converter(no.text if no is not None else None, c.tipo_dado)
    return saida


# ---------------------------------------------------------------- json ----
def _json_navegar(dado: Any, caminho: str) -> Any:
    """Caminho com ponto (ex. "DadosIniciais.TributacaoLucro") — segmento ausente, ou o dado deixar de ser
    um objeto no meio do caminho, vira `None` (nunca lança), mesmo espírito de um xpath que não acha nada."""
    atual = dado
    for seg in (caminho or "").split("."):
        if not seg or not isinstance(atual, dict):
            return None
        atual = atual.get(seg)
    return atual


def _json_para_texto(valor: Any) -> str | None:
    if valor is None:
        return None
    if isinstance(valor, bool):
        return "true" if valor else "false"
    return str(valor)


def extrair_json(conteudo: bytes, campos: list[GestaoTipoDocumentoCampo]) -> dict[str, Any]:
    """`xpath`/`repeticao_xpath` guardam um caminho com ponto em vez de xpath (mesmo reaproveitamento de
    colunas que o PDF já faz com `rotulo_ancora`/`captura`). Convenção especial: `xpath` começando com
    `"periodo:"` (ex. `"periodo:PeriodoApuracao.MesApuracao,PeriodoApuracao.AnoApuracao"`) deriva uma data
    "01/MM/AAAA" (dia fixo, só mês/ano importam) a partir de dois campos separados — único jeito de
    reaproveitar `periodo_bate_competencia` (que espera "dd/mm/aaaa") sem precisar de operação nova."""
    try:
        dado = json.loads(conteudo.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ErroExtracao(f"JSON inválido ou corrompido: {exc}") from exc
    saida: dict[str, Any] = {}
    for c in campos:
        if c.xpath.startswith("periodo:"):
            caminho_mes, _, caminho_ano = c.xpath.removeprefix("periodo:").partition(",")
            mes, ano = _json_navegar(dado, caminho_mes), _json_navegar(dado, caminho_ano)
            try:
                saida[c.campo] = f"01/{int(mes):02d}/{int(ano):04d}" if mes is not None and ano is not None else None
            except (TypeError, ValueError):
                saida[c.campo] = None
            continue
        if c.tipo_dado == "lista_registros" and c.repeticao_xpath:
            lista = _json_navegar(dado, c.repeticao_xpath)
            saida[c.campo] = [
                {k: _json_para_texto(v) for k, v in item.items()} for item in (lista or []) if isinstance(item, dict)
            ]
            continue
        saida[c.campo] = _converter(_json_para_texto(_json_navegar(dado, c.xpath)), c.tipo_dado)
    return saida


# ---------------------------------------------------------------- pdf ----
# Padrão do valor esperado depois (ou antes) do rótulo, por tipo de dado — evita depender de layout
# (mesma linha, linha seguinte, R$ e valor espalhados por várias linhas: tudo isso já vira espaço no texto
# normalizado abaixo, então o padrão só precisa achar a "forma" do valor na janela ao redor do rótulo).
_PADRAO_VALOR: dict[str, str] = {
    "decimal": r"R?\$?\s*(\d{1,3}(?:\.\d{3})*,\d{2}|\d+[.,]\d{2}|\d+)",
    "data_mmaaaa": r"(\d{2}/\d{4})",
    "data_aaaammdd": r"(\d{2}/\d{2}/\d{4})",
    # Formatado (14 dígitos com pontuação) ou só dígitos — cobre tanto o texto normal quanto o caso de
    # rótulo e valor colados num único "word" do PDF (ex. "CNPJ/CPF41.632.928/0001-76"), onde o recorte
    # genérico de texto livre (até 5 blocos separados por espaço) pegaria palavras demais depois do valor.
    "cnpj": r"(\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2})",
}
_JANELA = 120


def extrair_pdf(conteudo: bytes, campos: list[GestaoTipoDocumentoCampo]) -> dict[str, Any]:
    try:
        with pdfplumber.open(BytesIO(conteudo)) as pdf:
            texto = "\n".join(pagina.extract_text() or "" for pagina in pdf.pages)
            palavras = _palavras_posicionadas(pdf)
    except Exception as exc:
        raise ErroExtracao(f"PDF inválido ou corrompido: {exc}") from exc
    if not texto.strip():
        raise ErroExtracao("PDF sem texto extraível (provável imagem/digitalização) — confira manualmente.")
    normalizado = re.sub(r"\s+", " ", texto)
    saida: dict[str, Any] = {}
    for c in campos:
        bruto = _capturar_por_posicao(palavras, c)
        if bruto is None:
            bruto = _capturar(normalizado, c)
        saida[c.campo] = _converter(bruto, c.tipo_dado)
    return saida


def _capturar(texto: str, campo: GestaoTipoDocumentoCampo) -> str | None:
    if not campo.rotulo_ancora:
        return None
    rotulo_regex = r"\s+".join(re.escape(p) for p in campo.rotulo_ancora.split())
    m = re.search(rotulo_regex, texto, re.IGNORECASE)
    if not m:
        return None
    if campo.tipo_dado == "flag_presente":
        return "sim"
    antes = campo.captura == "antes"
    janela = texto[max(0, m.start() - _JANELA):m.start()] if antes else texto[m.end():m.end() + _JANELA]
    padrao = _PADRAO_VALOR.get(campo.tipo_dado)
    if padrao:
        achados = list(re.finditer(padrao, janela))
        if not achados:
            return None
        return achados[-1].group(1) if antes else achados[0].group(1)
    # Texto livre (razão social, CNPJ, ID...): próximo trecho "significativo" depois do rótulo.
    trecho = janela.strip()
    bruto = re.match(r"([\w./-]+(?:\s+[\w./-]+){0,4})", trecho)
    return bruto.group(1).strip() if bruto else (trecho[:60] or None)


# ------------------------------------------------------- pdf por posição (fallback) ----
# Páginas tratadas como uma coluna vertical contínua (desloca o "top" de cada página, para não colidir).
_ALTURA_PAGINA_VIRTUAL = 10_000.0
_JANELA_ABAIXO = 45.0
_TOLERANCIA_LINHA = 3.0


def _palavras_posicionadas(pdf: "pdfplumber.PDF") -> list[dict[str, Any]]:
    palavras: list[dict[str, Any]] = []
    deslocamento = 0.0
    for pagina in pdf.pages:
        for w in pagina.extract_words(use_text_flow=False, keep_blank_chars=False):
            palavras.append({
                "texto": w["text"], "x0": w["x0"], "x1": w["x1"],
                "top": w["top"] + deslocamento, "bottom": w["bottom"] + deslocamento,
            })
        deslocamento += _ALTURA_PAGINA_VIRTUAL
    return palavras


def _normalizar_token(t: str) -> str:
    # Mantém ":" (não remove, ao contrário da pontuação em geral): diferencia um rótulo real (ex. "CNPJ:")
    # de um título de seção homônimo sem ":" (ex. a aba "SUSPENSÕES" do MIT, que não é o rótulo do valor).
    return re.sub(r"[^\w/:]+", "", t, flags=re.UNICODE).lower()


def _localizar_rotulo_por_posicao(palavras: list[dict[str, Any]], rotulo: str) -> dict[str, float] | None:
    """Acha a sequência de palavras do rótulo mesmo que, no layout real, não fiquem contíguas no texto —
    aceita palavras lado a lado (mesma linha) OU empilhadas (mesma coluna, linha de baixo), que é como
    muitos layouts em grid/card quebram um rótulo de duas palavras (ex. "Total" numa linha, "Apurado:" na
    linha seguinte, mesma coluna)."""
    tokens = [_normalizar_token(t) for t in rotulo.split() if _normalizar_token(t)]
    if not tokens:
        return None
    melhor: dict[str, float] | None = None
    for inicio in palavras:
        if _normalizar_token(inicio["texto"]) != tokens[0]:
            continue
        sequencia = [inicio]
        cursor = inicio
        ok = True
        for tok in tokens[1:]:
            proximo = None
            for p in palavras:
                if _normalizar_token(p["texto"]) != tok:
                    continue
                mesma_linha = abs(p["top"] - cursor["top"]) <= _TOLERANCIA_LINHA and p["x0"] >= cursor["x0"]
                abaixo = (
                    0 <= p["top"] - cursor["bottom"] <= _JANELA_ABAIXO
                    and p["x1"] > cursor["x0"] - 60 and p["x0"] < cursor["x1"] + 60
                )
                if mesma_linha or abaixo:
                    if proximo is None or p["top"] < proximo["top"] or p["x0"] < proximo["x0"]:
                        proximo = p
            if proximo is None:
                ok = False
                break
            sequencia.append(proximo)
            cursor = proximo
        if not ok:
            continue
        caixa = {
            "x0": min(p["x0"] for p in sequencia), "x1": max(p["x1"] for p in sequencia),
            "top": min(p["top"] for p in sequencia), "bottom": max(p["bottom"] for p in sequencia),
        }
        if melhor is None or caixa["top"] < melhor["top"]:
            melhor = caixa
    return melhor


_LIMIAR_GAP_CELULA = 15.0


def _ate_lacuna(palavras_ordenadas: list[dict[str, Any]], *, reverso: bool = False) -> list[dict[str, Any]]:
    """Acumula palavras (já na ordem de leitura desejada) até achar uma lacuna grande entre duas
    consecutivas — marca o fim de uma "célula" de grid/tabela, tanto para a esquerda/direita do rótulo
    quanto para delimitar a largura da célula acima (serve nos dois sentidos, por isso o nome genérico)."""
    if not palavras_ordenadas:
        return []
    saida = [palavras_ordenadas[0]]
    for anterior, atual in zip(palavras_ordenadas, palavras_ordenadas[1:]):
        gap = (anterior["x0"] - atual["x1"]) if reverso else (atual["x0"] - anterior["x1"])
        if gap > _LIMIAR_GAP_CELULA:
            break
        saida.append(atual)
    return saida


def _faixa_horizontal_celula(palavras: list[dict[str, Any]], caixa: dict[str, float]) -> tuple[float, float]:
    """A "célula" que contém o rótulo, na própria linha dele: da última lacuna grande antes do rótulo até o
    fim do rótulo — para localizar, na linha de baixo, só o que está sob essa célula (não sob a vizinha).
    Útil quando o valor, na linha de baixo, fica alinhado à esquerda da célula (início de um bloco "nome +
    rótulo:") e não embaixo da palavra exata do rótulo."""
    mesma_linha = sorted((p for p in palavras if abs(p["top"] - caixa["top"]) <= _TOLERANCIA_LINHA), key=lambda p: p["x0"])
    anteriores = [p for p in mesma_linha if p["x1"] <= caixa["x0"] + 0.5]
    x0_celula = caixa["x0"]
    limite_direita = caixa["x0"]
    for p in reversed(anteriores):
        if limite_direita - p["x1"] > _LIMIAR_GAP_CELULA:
            break
        x0_celula, limite_direita = p["x0"], p["x0"]
    return x0_celula, caixa["x1"]


def _agrupar_linhas(palavras: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Agrupa palavras em linhas por proximidade de `top` (mesmo critério de `_TOLERANCIA_LINHA` usado em
    todo o arquivo), cada linha ordenada por `x0`, linhas ordenadas por `top` — para percorrer um bloco de
    texto linha a linha (ex. um valor que se estende por várias linhas dentro da mesma célula)."""
    ordenadas = sorted(palavras, key=lambda p: (p["top"], p["x0"]))
    linhas: list[list[dict[str, Any]]] = []
    for p in ordenadas:
        if linhas and abs(p["top"] - linhas[-1][0]["top"]) <= _TOLERANCIA_LINHA:
            linhas[-1].append(p)
        else:
            linhas.append([p])
    for linha in linhas:
        linha.sort(key=lambda p: p["x0"])
    return linhas


_PADRAO_CODIGO = re.compile(r"^[A-Za-z0-9./:-]+$")


def _detectar_juncao(linhas_valor: list[list[dict[str, Any]]]) -> str:
    """"Código" (ex. hash, protocolo, CNPJ): a quebra de linha do PDF corta no meio do valor, não numa
    palavra de verdade — junta sem espaço reconstrói o valor original. "Texto comum" (frase normal): o
    próprio PDF já separa as palavras — junta com espaço preserva a leitura. Decide pelo conteúdo: só
    "sem espaço" quando TODAS as palavras do valor forem só letras/dígitos/pontuação de código (sem
    acento), nunca uma palavra de texto normal no meio."""
    palavras = [p["texto"] for linha in linhas_valor for p in linha]
    if palavras and all(_PADRAO_CODIGO.match(t) for t in palavras):
        return "sem_espaco"
    return "com_espaco"


def _juntar_linhas(linhas: list[list[dict[str, Any]]], juncao: str) -> str:
    separador = "" if juncao == "sem_espaco" else " "
    return separador.join(p["texto"] for linha in linhas for p in linha)


def _bruto_area_relativa(palavras: list[dict[str, Any]], caixa_rotulo: dict[str, float], area_json: str) -> str | None:
    """Lê um campo mapeado por "quadro" (seleção de várias linhas, `captura="area"`): a área do valor é
    um deslocamento fixo a partir da posição do rótulo achado AGORA — geometria exata salva no
    mapeamento, não tolerância de distância (`_JANELA_ABAIXO` não entra aqui)."""
    try:
        area = json.loads(area_json or "{}")
        x0, x1 = float(area["x0"]), float(area["x1"])
        top, bottom = float(area["top"]), float(area["bottom"])
        juncao = area.get("juncao", "com_espaco")
    except (ValueError, KeyError, TypeError):
        return None
    abs_x0, abs_x1 = caixa_rotulo["x0"] + x0, caixa_rotulo["x0"] + x1
    abs_top, abs_bottom = caixa_rotulo["bottom"] + top, caixa_rotulo["bottom"] + bottom
    dentro = [
        p for p in palavras
        if abs_x0 <= (p["x0"] + p["x1"]) / 2 <= abs_x1 and abs_top <= (p["top"] + p["bottom"]) / 2 <= abs_bottom
    ]
    if not dentro:
        return None
    return _juntar_linhas(_agrupar_linhas(dentro), juncao)


def _finalizar_valor(bruto: str, campo: GestaoTipoDocumentoCampo, *, antes: bool = False) -> str | None:
    padrao = _PADRAO_VALOR.get(campo.tipo_dado)
    if padrao:
        achados = list(re.finditer(padrao, bruto))
        if not achados:
            return None
        return achados[-1].group(1) if antes else achados[0].group(1)
    # Pontuação solta na borda (ex. hífen separador que o rótulo não "consumiu", por não ter token
    # alfanumérico) não é parte do valor — só o texto normal (letras/dígitos) é. O corte em 60
    # caracteres é só para texto livre de uma linha só (evita pegar um parágrafo inteiro por engano); um
    # valor "area" (quadro de várias linhas) já tem o fim delimitado pela própria geometria salva —
    # cortar por tamanho aqui truncaria valores longos legítimos (ex. um identificador/hash que a quebra
    # de linha do PDF divide em pedaços, como o do SPED).
    limite = None if campo.captura == "area" else 60
    return bruto.strip()[:limite].strip(" -/:") or None


def _capturar_por_posicao(palavras: list[dict[str, Any]], campo: GestaoTipoDocumentoCampo) -> str | None:
    if not campo.rotulo_ancora:
        return None
    caixa = _localizar_rotulo_por_posicao(palavras, campo.rotulo_ancora)
    if not caixa:
        return None
    if campo.tipo_dado == "flag_presente":
        return "sim"
    if campo.captura == "area":
        bruto = _bruto_area_relativa(palavras, caixa, campo.area_relativa_json)
        return _finalizar_valor(bruto, campo) if bruto else None
    antes = campo.captura == "antes"
    abaixo = campo.captura == "abaixo"
    candidatos: list[dict[str, Any]] = []
    if not abaixo:
        lado = sorted(
            (p for p in palavras if abs(p["top"] - caixa["top"]) <= _TOLERANCIA_LINHA
             and (p["x0"] >= caixa["x1"] - 1 if not antes else p["x1"] <= caixa["x0"] + 1)),
            key=lambda p: p["x0"], reverse=antes,
        )
        candidatos = _ate_lacuna(lado, reverso=antes)
    if not candidatos:
        # Nada na mesma linha (lado indicado), ou `captura` já pede a linha de baixo: tenta a linha
        # imediatamente abaixo, dentro da "célula" do rótulo (comum em cards/grid: rótulo em cima, valor
        # embaixo, alinhado à esquerda da célula — não necessariamente sob o início exato do rótulo).
        x0_celula, x1_celula = _faixa_horizontal_celula(palavras, caixa)
        x0_margem, x1_margem = x0_celula - 5, x1_celula + 10
        candidatos = sorted(
            (p for p in palavras if 0 <= p["top"] - caixa["bottom"] <= _JANELA_ABAIXO
             and p["x1"] > x0_margem and p["x0"] < x1_margem),
            key=lambda p: p["x0"],
        )
        candidatos = _ate_lacuna(candidatos)
    if not candidatos:
        return None
    candidatos.sort(key=lambda p: (p["top"], p["x0"]))
    bruto = " ".join(p["texto"] for p in candidatos)
    return _finalizar_valor(bruto, campo, antes=antes)


# ---------------------------------------------------------------- mapeador visual ----
def palavras_por_pagina(conteudo: bytes) -> list[dict[str, Any]]:
    """Para o frontend desenhar o overlay clicável por página (sem o deslocamento virtual entre páginas
    usado internamente pela extração — aqui cada página é independente, com suas próprias dimensões)."""
    try:
        with pdfplumber.open(BytesIO(conteudo)) as pdf:
            return [
                {
                    "largura": pagina.width, "altura": pagina.height,
                    "palavras": [
                        {"texto": w["text"], "x0": w["x0"], "x1": w["x1"], "top": w["top"], "bottom": w["bottom"]}
                        for w in pagina.extract_words(use_text_flow=False, keep_blank_chars=False)
                    ],
                }
                for pagina in pdf.pages
            ]
    except Exception as exc:
        raise ErroExtracao(f"PDF inválido ou corrompido: {exc}") from exc


_PADRAO_NUMERICO = re.compile(r"^r\$$|^[\d.,%/-]+$", re.IGNORECASE)
_LIMIAR_PULO_NUMERICO = 150.0


def _eh_numerico(texto: str) -> bool:
    return bool(_PADRAO_NUMERICO.match(texto.strip()))


def _candidatos_mesma_linha(palavras: list[dict[str, Any]], caixa: dict[str, float]) -> list[str]:
    """Candidatos a rótulo à esquerda do valor selecionado (uma palavra ou um bloco de várias, mesma
    linha) — pulando por cima de outras colunas de valor (números/moeda) até achar a primeira sequência de
    texto, do mais curto (só a última palavra de texto) ao mais longo (a "célula" inteira, por lacuna
    horizontal)."""
    mesma_linha = sorted((p for p in palavras if abs(p["top"] - caixa["top"]) <= _TOLERANCIA_LINHA), key=lambda p: p["x0"])
    anteriores = list(reversed([p for p in mesma_linha if p["x1"] <= caixa["x0"] + 0.5]))
    cursor_x0 = caixa["x0"]
    i = 0
    while i < len(anteriores) and _eh_numerico(anteriores[i]["texto"]):
        if cursor_x0 - anteriores[i]["x1"] > _LIMIAR_PULO_NUMERICO:
            return []
        cursor_x0 = anteriores[i]["x0"]
        i += 1
    restantes = anteriores[i:]
    if not restantes or _eh_numerico(restantes[0]["texto"]) or cursor_x0 - restantes[0]["x1"] > _LIMIAR_PULO_NUMERICO:
        return []
    bloco = list(reversed(_ate_lacuna(restantes, reverso=True)))  # ordem de leitura esquerda->direita
    return [" ".join(p["texto"] for p in bloco[len(bloco) - n:]) for n in range(1, len(bloco) + 1)]


def _faixa_horizontal_celula_direita(palavras: list[dict[str, Any]], ancora: dict[str, float]) -> tuple[float, float]:
    """Espelho de `_faixa_horizontal_celula`: estende a célula de uma palavra-âncora para a DIREITA, até a
    próxima lacuna grande — usado para achar a extensão completa de uma "frase-célula" na linha acima de um
    valor, a partir da primeira palavra dela que tem sobreposição horizontal com o valor."""
    mesma_linha = sorted((p for p in palavras if abs(p["top"] - ancora["top"]) <= _TOLERANCIA_LINHA), key=lambda p: p["x0"])
    posteriores = [p for p in mesma_linha if p["x0"] >= ancora["x1"] - 0.5]
    x1_celula = ancora["x1"]
    limite_esquerda = ancora["x1"]
    for p in posteriores:
        if p["x0"] - limite_esquerda > _LIMIAR_GAP_CELULA:
            break
        x1_celula, limite_esquerda = p["x1"], p["x1"]
    return ancora["x0"], x1_celula


def _candidatos_linha_acima(palavras: list[dict[str, Any]], caixa: dict[str, float]) -> list[str]:
    """Candidatos a rótulo na linha imediatamente acima do valor selecionado, mesma coluna (caso "Total"
    numa linha, "Apurado:" valor na linha de baixo) — do mais curto (só a última palavra da célula de cima)
    ao mais longo (a célula inteira). `caixa` é a palavra clicada ou, para um valor em várias linhas, só a
    PRIMEIRA linha selecionada (é acima dela, não do bloco inteiro, que mora o rótulo)."""
    candidatas_acima = [p for p in palavras if 0 <= caixa["top"] - p["bottom"] <= _JANELA_ABAIXO]
    if not candidatas_acima:
        return []
    bottom_mais_proximo = max(p["bottom"] for p in candidatas_acima)
    linha_acima = sorted(
        (p for p in candidatas_acima if abs(p["bottom"] - bottom_mais_proximo) <= _TOLERANCIA_LINHA),
        key=lambda p: p["x0"],
    )
    x0_celula, x1_celula = _faixa_horizontal_celula(palavras, caixa)
    overlap = [p for p in linha_acima if p["x1"] > x0_celula - 5 and p["x0"] < x1_celula + 10]
    if not overlap:
        return []
    x0_c, x1_c = _faixa_horizontal_celula_direita(palavras, overlap[0])
    bloco = sorted((p for p in linha_acima if x0_c - 0.5 <= p["x0"] and p["x1"] <= x1_c + 0.5), key=lambda p: p["x0"])
    if not bloco:
        return []
    return [" ".join(p["texto"] for p in bloco[len(bloco) - n:]) for n in range(1, len(bloco) + 1)]


def _mesmo_valor(bruto: str, texto_clicado: str, tipo_dado: str) -> bool:
    """Confere se o valor que a extração real recuperaria de fato corresponde à palavra clicada — rejeita
    candidatos plausíveis mas que acertaram a célula errada (ex. tabela com o mesmo rótulo à esquerda de
    duas colunas de valor: o rótulo sozinho não diferencia qual coluna, então sem essa checagem o motor
    sempre devolveria a primeira coluna, nunca a que foi clicada)."""
    if tipo_dado == "decimal":
        a, b = _texto_para_decimal(bruto), _texto_para_decimal(texto_clicado)
        return a is not None and a == b
    return _normalizar_token(bruto) == _normalizar_token(texto_clicado)


def sugerir_rotulo(
    palavras: list[dict[str, Any]], indices: list[int], tipo_dado: str, juncao_forcada: str | None = None,
) -> dict[str, Any] | None:
    """Problema inverso da extração: dado os índices das palavras selecionadas pelo usuário, acha o campo
    a mapear. Seleção de UMA linha só (um clique, ou um arrasto curto): o VALOR é a seleção inteira — gera
    candidatos a rótulo (mesma linha à esquerda, depois linha de cima) do mais curto ao mais longo, confirma
    cada um rodando a extração de verdade (`_capturar_por_posicao`) e só aceita quando o valor recuperado
    bate com a própria seleção (`_mesmo_valor`) — sem isso, um rótulo ambíguo (repetido em mais de uma
    coluna da mesma linha) sempre resolveria para a primeira coluna, nunca a selecionada.

    Seleção de VÁRIAS linhas ("quadro" arrastado por cima do campo inteiro): determinístico, sem
    adivinhação nem tolerância de distância — a 1ª linha selecionada PRECISA terminar em ":" (é o rótulo);
    as linhas abaixo dela, dentro da seleção, são o valor (`captura="area"`), guardado como deslocamento
    relativo à posição do próprio rótulo (reaplicável buscando o rótulo pelo texto num documento novo, sem
    qualquer janela de distância fixa)."""
    selecionadas = [palavras[i] for i in indices if 0 <= i < len(palavras)]
    if not selecionadas:
        return None
    campo_fake = SimpleNamespace(tipo_dado=tipo_dado, rotulo_ancora="", captura="")
    if tipo_dado == "flag_presente":
        alvo = selecionadas[0]
        mesma_linha = sorted((p for p in palavras if abs(p["top"] - alvo["top"]) <= _TOLERANCIA_LINHA), key=lambda p: p["x0"])
        pos = next(i for i, p in enumerate(mesma_linha) if p is alvo)
        bloco = _ate_lacuna(mesma_linha[pos:])
        texto = " ".join(p["texto"] for p in bloco)
        campo_fake.rotulo_ancora, campo_fake.captura = texto, ""
        if _capturar_por_posicao(palavras, campo_fake):
            return {"rotuloAncora": texto, "captura": "", "valorPreview": "sim"}
        return None

    def _testar(rotulo_texto: str, captura: str, valor_esperado: str) -> dict[str, str] | None:
        campo_fake.rotulo_ancora, campo_fake.captura = rotulo_texto, captura
        valor = _capturar_por_posicao(palavras, campo_fake)
        if valor and _mesmo_valor(valor, valor_esperado, tipo_dado):
            return {"rotuloAncora": rotulo_texto, "captura": captura, "valorPreview": str(valor)}
        return None

    linhas_selecao = _agrupar_linhas(selecionadas)
    if len(linhas_selecao) == 1:
        caixa_alvo = {
            "x0": min(p["x0"] for p in selecionadas), "x1": max(p["x1"] for p in selecionadas),
            "top": min(p["top"] for p in selecionadas), "bottom": max(p["bottom"] for p in selecionadas),
        }
        valor_selecionado = " ".join(p["texto"] for p in sorted(selecionadas, key=lambda p: p["x0"]))
        candidatos = (
            [(texto, "") for texto in _candidatos_mesma_linha(palavras, caixa_alvo)]
            + [(texto, "abaixo") for texto in _candidatos_linha_acima(palavras, caixa_alvo)]
        )
        for rotulo_texto, captura in candidatos:
            resultado = _testar(rotulo_texto, captura, valor_selecionado)
            if resultado:
                return resultado
        return None

    # Quadro (rótulo + valor juntos): a 1ª linha selecionada tem que terminar em ":" — sem isso não dá pra
    # saber onde acaba o rótulo e começa o valor, então melhor avisar (None) que adivinhar errado.
    primeira_linha = linhas_selecao[0]
    if not primeira_linha[-1]["texto"].rstrip().endswith(":"):
        return None
    linhas_valor = linhas_selecao[1:]
    if not linhas_valor:
        return None
    rotulo_texto = " ".join(p["texto"] for p in primeira_linha)
    caixa_rotulo = {
        "x0": min(p["x0"] for p in primeira_linha), "x1": max(p["x1"] for p in primeira_linha),
        "top": min(p["top"] for p in primeira_linha), "bottom": max(p["bottom"] for p in primeira_linha),
    }
    caixa_valor = {
        "x0": min(p["x0"] for linha in linhas_valor for p in linha),
        "x1": max(p["x1"] for linha in linhas_valor for p in linha),
        "top": min(p["top"] for linha in linhas_valor for p in linha),
        "bottom": max(p["bottom"] for linha in linhas_valor for p in linha),
    }
    juncao = juncao_forcada or _detectar_juncao(linhas_valor)
    valor_preview = _juntar_linhas(linhas_valor, juncao)
    area = {
        "x0": caixa_valor["x0"] - caixa_rotulo["x0"], "x1": caixa_valor["x1"] - caixa_rotulo["x0"],
        "top": caixa_valor["top"] - caixa_rotulo["bottom"], "bottom": caixa_valor["bottom"] - caixa_rotulo["bottom"],
        "juncao": juncao,
    }
    return {"rotuloAncora": rotulo_texto, "captura": "area", "valorPreview": valor_preview, "area": area}


def arvore_xml(conteudo: bytes) -> dict[str, Any]:
    """Árvore clicável para o mapeador: cada nó traz `xpath`/`repeticaoXpath` já prontos para gravar no
    campo (um clique num nó folha dentro de uma lista, ex. `DebitosApurados/DebitoApurado/codTrib`, já
    separa os dois — `xpath="codTrib"` relativo ao item, `repeticaoXpath="DebitosApurados/DebitoApurado"`)."""
    try:
        raiz = _remover_namespaces(DefusedET.fromstring(conteudo))
    except Exception as exc:
        raise ErroExtracao(f"XML inválido ou corrompido: {exc}") from exc

    def montar(elemento: Any, caminho: list[str], caminho_repeticao: str) -> dict[str, Any]:
        filhos_el = list(elemento)
        contagem: dict[str, int] = {}
        for f in filhos_el:
            contagem[f.tag] = contagem.get(f.tag, 0) + 1
        filhos_saida = []
        for f in filhos_el:
            if contagem[f.tag] > 1:
                filhos_saida.append(montar(f, [], "/".join(caminho + [f.tag])))
            else:
                filhos_saida.append(montar(f, caminho + [f.tag], caminho_repeticao))
        return {
            "tag": elemento.tag,
            "xpath": "/".join(caminho),
            "repeticaoXpath": caminho_repeticao,
            "texto": (elemento.text or "").strip() if not filhos_el else None,
            "filhos": filhos_saida,
        }

    return montar(raiz, [], "")
