/** Mapeador visual (Catálogo › Documentos e validação › "Mapear no documento de exemplo"): em vez de
 * digitar rótulo-âncora/xpath olhando o documento na mão, sobe um arquivo de exemplo e clica no campo.
 * PDF: clica no VALOR — o backend sugere o rótulo mais próximo (`sugerirCampo`) e devolve uma prévia do que
 * seria extraído; o usuário confirma ou clica em outro ponto. XML: árvore clicável, clique num nó folha já
 * traz `xpath`/`repeticaoXpath` prontos (sem precisar de sugestão — é determinístico). */
import { useEffect, useRef, useState } from 'react';
import * as pdfjsLib from 'pdfjs-dist';
import pdfjsWorker from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import { Download, FileUp, MousePointerClick } from 'lucide-react';
import Modal from '../../../components/ui/Modal';
import { useToast } from '../../../components/ui';
import { validacaoApi, mensagemErro } from '../services/validacaoApi';
import type {
  AnexoExemplo, AreaRelativa, Captura, ExemploPdf, FormatoDocumento, Juncao, NoXml, PaginaExemplo, SugestaoCampo,
  TipoDado,
} from '../core/tiposValidacao';

// Em vez de só setar workerSrc e deixar o pdf.js inferir como instanciar o worker: em alguns
// ambientes o probe automático (classic worker -> module worker -> "fake worker" via import()
// dinâmico na thread principal) falha nos dois primeiros silenciosamente e cai no terceiro, que
// por sua vez tropeça em bloqueios de rede/CSP que não afetam um module Worker direto. Instancia
// explicitamente como module worker, que é o formato real do arquivo (`pdf.worker.min.mjs`).
pdfjsLib.GlobalWorkerOptions.workerPort = new Worker(pdfjsWorker, { type: 'module' });

const ROTULO_CAPTURA_MAPA: Record<Captura, string> = {
  '': 'no próprio rótulo', depois: 'depois do rótulo', antes: 'antes do rótulo',
  abaixo: 'na linha abaixo do rótulo', area: 'área do quadro (rótulo + valor em várias linhas)',
};
const ESCALA = 1.5;
// Arrasto menor que isso (em pixels de tela) conta como clique simples, não seleção de área.
const LIMIAR_CLIQUE_PX = 4;

export interface ResultadoMapeamento {
  rotuloAncora?: string; captura?: Captura; area?: AreaRelativa; xpath?: string; repeticaoXpath?: string;
}

interface Props {
  formato: FormatoDocumento;
  tipoDado: TipoDado;
  tipoDocumentoCodigo: string;
  onConfirmar: (resultado: ResultadoMapeamento) => void;
  onFechar: () => void;
}

export default function MapeadorDocumento({ formato, tipoDado, tipoDocumentoCodigo, onConfirmar, onFechar }: Props) {
  const { toast } = useToast();
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [exemploPdf, setExemploPdf] = useState<ExemploPdf | null>(null);
  const [bytesPdf, setBytesPdf] = useState<ArrayBuffer | null>(null);
  const [arvore, setArvore] = useState<NoXml | null>(null);
  const [arquivoUrl, setArquivoUrl] = useState<string | null>(null);
  const [arquivoNome, setArquivoNome] = useState('');
  const [anexos, setAnexos] = useState<AnexoExemplo[]>([]);

  useEffect(() => () => { if (arquivoUrl) URL.revokeObjectURL(arquivoUrl); }, [arquivoUrl]);

  useEffect(() => {
    if (!tipoDocumentoCodigo || formato === 'json') return;
    let vivo = true;
    validacaoApi.anexosExemplo(tipoDocumentoCodigo)
      .then((a) => { if (vivo) setAnexos(a); })
      .catch(() => { if (vivo) setAnexos([]); });
    return () => { vivo = false; };
  }, [tipoDocumentoCodigo, formato]);

  const escolherArquivo = async (arquivo: File) => {
    setCarregando(true);
    setErro(null);
    try {
      if (formato === 'pdf') {
        const [estrutura, bytes] = await Promise.all([validacaoApi.mapearExemploPdf(arquivo), arquivo.arrayBuffer()]);
        setExemploPdf(estrutura);
        setBytesPdf(bytes);
      } else {
        setArvore(await validacaoApi.mapearExemploXml(arquivo));
        setArquivoUrl(URL.createObjectURL(arquivo));
        setArquivoNome(arquivo.name);
      }
    } catch (e) {
      setErro(mensagemErro(e));
    } finally {
      setCarregando(false);
    }
  };

  const escolherAnexo = async (anexo: AnexoExemplo) => {
    setCarregando(true);
    setErro(null);
    try {
      const estrutura = await validacaoApi.mapearAnexoExemplo(anexo.id);
      const url = validacaoApi.urlAnexoExemplo(anexo.id);
      if (estrutura.formato === 'pdf' && estrutura.pdf) {
        const resp = await fetch(url, { credentials: 'include' });
        if (!resp.ok) throw new Error('Não consegui baixar o anexo.');
        setExemploPdf(estrutura.pdf);
        setBytesPdf(await resp.arrayBuffer());
      } else if (estrutura.formato === 'xml' && estrutura.xml) {
        setArvore(estrutura.xml);
        setArquivoUrl(url);
        setArquivoNome(anexo.nomeOriginal);
      }
    } catch (e) {
      setErro(mensagemErro(e));
    } finally {
      setCarregando(false);
    }
  };

  return (
    <Modal aberto largo titulo="Mapear no documento de exemplo"
      sub={formato === 'pdf' ? 'Clique no valor que o campo deve capturar.' : 'Clique na tag que o campo deve capturar.'}
      onFechar={onFechar}>
      {!exemploPdf && !arvore && (
        <div className="stack">
          <label className="btn primary small" style={{ width: 'fit-content', cursor: 'pointer' }}>
            <FileUp size={13} strokeWidth={1.75} aria-hidden /> {carregando ? 'Processando…' : `Subir ${formato.toUpperCase()} de exemplo`}
            <input type="file" accept={formato === 'pdf' ? '.pdf' : '.xml'} hidden disabled={carregando}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) void escolherArquivo(f); }} />
          </label>
          {!!anexos.length && (
            <div className="stack" style={{ marginTop: 8 }}>
              <div className="hint">Ou use um anexo que já foi enviado para alguma ocorrência:</div>
              {anexos.map((a) => (
                <button key={a.id} type="button" className="btn small ghost" disabled={carregando}
                  style={{ width: 'fit-content' }} onClick={() => { void escolherAnexo(a); }}>
                  {a.nomeOriginal} — {a.empresaNome} ({a.competenciaReferencia})
                </button>
              ))}
            </div>
          )}
          {erro && <div className="hint err">{erro}</div>}
        </div>
      )}
      {exemploPdf && bytesPdf && (
        <MapeadorPdf exemplo={exemploPdf} bytes={bytesPdf} tipoDado={tipoDado} onConfirmar={onConfirmar}
          onErro={(msg) => toast(msg, 'err')} />
      )}
      {arvore && <MapeadorXml raiz={arvore} arquivoUrl={arquivoUrl} arquivoNome={arquivoNome} onConfirmar={onConfirmar} />}
    </Modal>
  );
}

function MapeadorPdf({ exemplo, bytes, tipoDado, onConfirmar, onErro }: {
  exemplo: ExemploPdf; bytes: ArrayBuffer; tipoDado: TipoDado;
  onConfirmar: (r: ResultadoMapeamento) => void; onErro: (msg: string) => void;
}) {
  const [paginaAtual, setPaginaAtual] = useState(0);
  const [sugerindo, setSugerindo] = useState(false);
  const [sugestao, setSugestao] = useState<SugestaoCampo | null>(null);
  const [pdfDoc, setPdfDoc] = useState<pdfjsLib.PDFDocumentProxy | null>(null);
  const [desenhando, setDesenhando] = useState(false);
  const [selecao, setSelecao] = useState<{ x0: number; y0: number; x1: number; y1: number } | null>(null);
  const [indiceHover, setIndiceHover] = useState<number | null>(null);
  const [ultimosIndices, setUltimosIndices] = useState<number[]>([]);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const arrastandoRef = useRef<{ x: number; y: number } | null>(null);
  const pagina: PaginaExemplo = exemplo.paginas[paginaAtual];

  useEffect(() => {
    let vivo = true;
    const aviso = setTimeout(() => {
      if (vivo) {
        onErro('O PDF está demorando demais para carregar — alguma extensão do navegador (bloqueador de '
          + 'anúncios, antivírus corporativo) pode estar impedindo o carregamento. Tente numa aba anônima.');
      }
    }, 8000);
    pdfjsLib.getDocument({ data: bytes.slice(0), disableWorkerRendering: true }).promise.then((doc) => {
      clearTimeout(aviso);
      if (vivo) setPdfDoc(doc);
    }).catch((e) => {
      clearTimeout(aviso);
      if (vivo) onErro(`Não consegui exibir o PDF — ${e instanceof Error ? e.message : String(e)}`);
    });
    return () => { vivo = false; clearTimeout(aviso); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bytes]);

  useEffect(() => {
    let vivo = true;
    (async () => {
      try {
        const canvas = canvasRef.current;
        if (!pdfDoc || !canvas) return;
        setDesenhando(true);
        const paginaPdf = await pdfDoc.getPage(paginaAtual + 1);
        const viewport = paginaPdf.getViewport({ scale: ESCALA });
        canvas.width = viewport.width;
        canvas.height = viewport.height;
        if (!vivo) return;
        await paginaPdf.render({ canvas, viewport }).promise;
      } catch (e) {
        if (vivo) onErro(`Não consegui desenhar a página — ${e instanceof Error ? e.message : String(e)}`);
      } finally {
        if (vivo) setDesenhando(false);
      }
    })();
    return () => { vivo = false; };
    // onErro de propósito fora das deps: é recriado a cada render do pai (closure inline do
    // toast) e, se entrasse aqui, reiniciaria este efeito em loop, cancelando o render() anterior
    // (troca de canvas.width/height) antes de ele terminar — o canvas nunca chegava a mostrar nada.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pdfDoc, paginaAtual]);

  const sugerirPara = async (indices: number[], juncaoForcada?: Juncao) => {
    if (indices.length === 0) return;
    setUltimosIndices(indices);
    setSugerindo(true);
    setSugestao(null);
    try {
      const r = await validacaoApi.sugerirCampo(pagina.palavras, indices, tipoDado, juncaoForcada);
      setSugestao(r);
    } catch (e) {
      onErro(mensagemErro(e));
    } finally {
      setSugerindo(false);
    }
  };

  const posicaoRelativa = (e: { clientX: number; clientY: number }): { x: number; y: number } => {
    const container = containerRef.current;
    if (!container) return { x: 0, y: 0 };
    const rect = container.getBoundingClientRect();
    return { x: e.clientX - rect.left + container.scrollLeft, y: e.clientY - rect.top + container.scrollTop };
  };

  const palavraMaisProxima = (px: number, py: number): number => {
    let melhorIndice = -1;
    let melhorDistancia = Infinity;
    pagina.palavras.forEach((palavra, i) => {
      const dentro = px >= palavra.x0 && px <= palavra.x1 && py >= palavra.top && py <= palavra.bottom;
      const cx = (palavra.x0 + palavra.x1) / 2;
      const cy = (palavra.top + palavra.bottom) / 2;
      const distancia = dentro ? 0 : Math.hypot(cx - px, cy - py);
      if (distancia < melhorDistancia) { melhorDistancia = distancia; melhorIndice = i; }
    });
    return melhorIndice;
  };

  const aoMouseDown = (e: { clientX: number; clientY: number }) => {
    const p = posicaoRelativa(e);
    arrastandoRef.current = p;
    setSelecao({ x0: p.x, y0: p.y, x1: p.x, y1: p.y });
  };

  const aoMouseMove = (e: { clientX: number; clientY: number }) => {
    const p = posicaoRelativa(e);
    if (!arrastandoRef.current) {
      setIndiceHover(palavraMaisProxima(p.x / ESCALA, p.y / ESCALA));
      return;
    }
    setSelecao({ x0: arrastandoRef.current.x, y0: arrastandoRef.current.y, x1: p.x, y1: p.y });
  };

  const finalizarSelecao = () => {
    const inicio = arrastandoRef.current;
    arrastandoRef.current = null;
    setIndiceHover(null);
    if (!inicio || !selecao) { setSelecao(null); return; }
    const deslocamento = Math.hypot(selecao.x1 - selecao.x0, selecao.y1 - selecao.y0);
    const indices: number[] = [];
    if (deslocamento < LIMIAR_CLIQUE_PX) {
      // Clique simples: a palavra sob o ponto (ou a mais próxima, se o clique não acertou nenhuma).
      const indice = palavraMaisProxima(selecao.x1 / ESCALA, selecao.y1 / ESCALA);
      if (indice >= 0) indices.push(indice);
    } else {
      const esquerda = Math.min(selecao.x0, selecao.x1) / ESCALA;
      const direita = Math.max(selecao.x0, selecao.x1) / ESCALA;
      const topo = Math.min(selecao.y0, selecao.y1) / ESCALA;
      const baixo = Math.max(selecao.y0, selecao.y1) / ESCALA;
      pagina.palavras.forEach((palavra, i) => {
        const cx = (palavra.x0 + palavra.x1) / 2;
        const cy = (palavra.top + palavra.bottom) / 2;
        if (cx >= esquerda && cx <= direita && cy >= topo && cy <= baixo) indices.push(i);
      });
    }
    setSelecao(null);
    void sugerirPara(indices);
  };

  return (
    <div className="stack">
      {exemplo.paginas.length > 1 && (
        <div className="row" style={{ gap: 8 }}>
          <button type="button" className="btn small ghost" disabled={paginaAtual === 0}
            onClick={() => { setPaginaAtual((p) => p - 1); setSugestao(null); }}>Página anterior</button>
          <span className="hint">Página {paginaAtual + 1} de {exemplo.paginas.length}</span>
          <button type="button" className="btn small ghost" disabled={paginaAtual === exemplo.paginas.length - 1}
            onClick={() => { setPaginaAtual((p) => p + 1); setSugestao(null); }}>Próxima página</button>
        </div>
      )}
      {!pdfDoc && <div className="hint">Carregando PDF…</div>}
      {pdfDoc && desenhando && <div className="hint">Desenhando a página…</div>}
      <div ref={containerRef}
        style={{ position: 'relative', overflow: 'auto', maxHeight: '60vh', border: '1px solid var(--borda, #ddd)', cursor: 'crosshair' }}
        onMouseDown={aoMouseDown} onMouseMove={aoMouseMove} onMouseUp={finalizarSelecao} onMouseLeave={finalizarSelecao}>
        <canvas ref={canvasRef} style={{ display: 'block' }} />
        {pagina.palavras.map((p, i) => (
          <div key={i} title={p.texto}
            style={{
              position: 'absolute', left: p.x0 * ESCALA, top: p.top * ESCALA,
              width: (p.x1 - p.x0) * ESCALA, height: (p.bottom - p.top) * ESCALA, pointerEvents: 'none',
              background: i === indiceHover ? 'rgba(37, 99, 235, 0.35)' : 'rgba(37, 99, 235, 0.08)',
              outline: i === indiceHover ? '2px solid rgba(37, 99, 235, 0.7)' : 'none', outlineOffset: 1,
            }} />
        ))}
        {selecao && (
          <div style={{
            position: 'absolute', pointerEvents: 'none',
            left: Math.min(selecao.x0, selecao.x1), top: Math.min(selecao.y0, selecao.y1),
            width: Math.abs(selecao.x1 - selecao.x0), height: Math.abs(selecao.y1 - selecao.y0),
            background: 'rgba(37, 99, 235, 0.2)', border: '1px solid rgba(37, 99, 235, 0.8)',
          }} />
        )}
      </div>
      <div className="hint"><MousePointerClick size={12} strokeWidth={1.75} aria-hidden /> Arraste para marcar o
        valor que este campo deve capturar (um clique simples também funciona para um valor de uma palavra só).
        Para um campo em várias linhas (ex. um identificador quebrado em 2 linhas), arraste incluindo o próprio
        rótulo (ex. "Número do Recibo:") junto com o valor.</div>
      {sugerindo && <div className="hint">Procurando rótulo…</div>}
      {sugestao && (
        <div className="card tight">
          <div><strong>Rótulo detectado:</strong> {sugestao.rotuloAncora}</div>
          <div><strong>Onde capturar:</strong> {ROTULO_CAPTURA_MAPA[sugestao.captura]}</div>
          <div><strong>Valor de exemplo:</strong> {sugestao.valorPreview}</div>
          <div className="row" style={{ gap: 8, marginTop: 8 }}>
            <button type="button" className="btn primary small"
              onClick={() => onConfirmar({
                rotuloAncora: sugestao.rotuloAncora, captura: sugestao.captura, area: sugestao.area ?? undefined,
              })}>
              Usar esta sugestão
            </button>
            {sugestao.captura === 'area' && sugestao.area && (
              <button type="button" className="btn small ghost"
                onClick={() => {
                  const oposta: Juncao = sugestao.area!.juncao === 'sem_espaco' ? 'com_espaco' : 'sem_espaco';
                  void sugerirPara(ultimosIndices, oposta);
                }}>
                {sugestao.area.juncao === 'sem_espaco' ? 'Juntar linhas com espaço (texto)' : 'Juntar linhas sem espaço (código)'}
              </button>
            )}
            <button type="button" className="btn small ghost" onClick={() => setSugestao(null)}>Tentar outro ponto</button>
          </div>
        </div>
      )}
    </div>
  );
}

function MapeadorXml({ raiz, arquivoUrl, arquivoNome, onConfirmar }: {
  raiz: NoXml; arquivoUrl: string | null; arquivoNome: string; onConfirmar: (r: ResultadoMapeamento) => void;
}) {
  return (
    <div className="stack">
      <div className="row spread">
        <div className="hint">Clique na tag que este campo deve capturar.</div>
        {arquivoUrl && (
          <a className="btn small ghost" href={arquivoUrl} download={arquivoNome} target="_blank" rel="noreferrer">
            <Download size={13} strokeWidth={1.75} aria-hidden /> Baixar {arquivoNome}
          </a>
        )}
      </div>
      <div style={{ maxHeight: '60vh', overflow: 'auto' }}>
        <NoArvore no={raiz} nivel={0} onConfirmar={onConfirmar} />
      </div>
    </div>
  );
}

function NoArvore({ no, nivel, onConfirmar }: { no: NoXml; nivel: number; onConfirmar: (r: ResultadoMapeamento) => void }) {
  const folha = no.filhos.length === 0;
  return (
    <div style={{ marginLeft: nivel * 16 }}>
      {folha ? (
        <button type="button" className="btn small ghost" style={{ width: 'fit-content' }}
          onClick={() => onConfirmar({ xpath: no.xpath, repeticaoXpath: no.repeticaoXpath })}>
          &lt;{no.tag}&gt; {no.texto ? <span className="hint">{no.texto}</span> : null}
        </button>
      ) : (
        <div className="hint" style={{ fontWeight: 600 }}>&lt;{no.tag}&gt;</div>
      )}
      {no.filhos.map((f, i) => <NoArvore key={i} no={f} nivel={nivel + 1} onConfirmar={onConfirmar} />)}
    </div>
  );
}
