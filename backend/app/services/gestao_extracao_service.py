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
"""
import re
from decimal import Decimal, InvalidOperation
from io import BytesIO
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


def _converter(bruto: str | None, tipo_dado: str) -> Any:
    if bruto is None:
        return None
    bruto = bruto.strip()
    if not bruto:
        return None
    if tipo_dado == "decimal":
        return _texto_para_decimal(bruto)
    return bruto


# ---------------------------------------------------------------- xml ----
def extrair_xml(conteudo: bytes, campos: list[GestaoTipoDocumentoCampo]) -> dict[str, Any]:
    try:
        raiz = DefusedET.fromstring(conteudo)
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


# ---------------------------------------------------------------- pdf ----
# Padrão do valor esperado depois (ou antes) do rótulo, por tipo de dado — evita depender de layout
# (mesma linha, linha seguinte, R$ e valor espalhados por várias linhas: tudo isso já vira espaço no texto
# normalizado abaixo, então o padrão só precisa achar a "forma" do valor na janela ao redor do rótulo).
_PADRAO_VALOR: dict[str, str] = {
    "decimal": r"R?\$?\s*(\d{1,3}(?:\.\d{3})*,\d{2}|\d+[.,]\d{2}|\d+)",
    "data_mmaaaa": r"(\d{2}/\d{4})",
    "data_aaaammdd": r"(\d{2}/\d{2}/\d{4})",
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


def _capturar_por_posicao(palavras: list[dict[str, Any]], campo: GestaoTipoDocumentoCampo) -> str | None:
    if not campo.rotulo_ancora:
        return None
    caixa = _localizar_rotulo_por_posicao(palavras, campo.rotulo_ancora)
    if not caixa:
        return None
    if campo.tipo_dado == "flag_presente":
        return "sim"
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
        candidatos = sorted(
            (p for p in palavras if 0 <= p["top"] - caixa["bottom"] <= _JANELA_ABAIXO
             and p["x1"] > x0_celula - 5 and p["x0"] < x1_celula + 10),
            key=lambda p: p["x0"],
        )
        candidatos = _ate_lacuna(candidatos)
    if not candidatos:
        return None
    candidatos.sort(key=lambda p: (p["top"], p["x0"]))
    bruto = " ".join(p["texto"] for p in candidatos)
    padrao = _PADRAO_VALOR.get(campo.tipo_dado)
    if padrao:
        achados = list(re.finditer(padrao, bruto))
        if not achados:
            return None
        return achados[-1].group(1) if antes else achados[0].group(1)
    # Pontuação solta na borda (ex. hífen separador que o rótulo não "consumiu", por não ter token
    # alfanumérico) não é parte do valor — só o texto normal (letras/dígitos) é.
    return bruto.strip()[:60].strip(" -/:") or None
