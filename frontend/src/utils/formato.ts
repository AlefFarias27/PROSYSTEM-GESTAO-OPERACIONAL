/** Formatação e parsing compartilhados pelos módulos (pt-BR, BRL). */

const fmtMoney = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

/** R$ 1.234,56 */
export function money(v: number | null | undefined): string {
  return fmtMoney.format(Number(v) || 0);
}

/** R$ 1,2 mi · R$ 350 mil · R$ 12,00 — para KPIs e barras. */
export function compact(v: number | null | undefined): string {
  const n = Number(v) || 0;
  const a = Math.abs(n);
  const f = (x: number) => x.toLocaleString('pt-BR', { maximumFractionDigits: 1 });
  if (a >= 1e9) return `R$ ${f(n / 1e9)} bi`;
  if (a >= 1e6) return `R$ ${f(n / 1e6)} mi`;
  if (a >= 1e3) return `R$ ${f(n / 1e3)} mil`;
  return money(n);
}

/** 12,3% — `null`/NaN vira «-». */
export function pct(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return '-';
  return (Number(v) * 100).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
}

/** Inteiro com separador de milhar: 75.576 */
export function inteiro(v: number | null | undefined): string {
  return (Number(v) || 0).toLocaleString('pt-BR');
}

/** Converte célula de planilha em número: aceita "1.234,56", "R$ 12", 12.5, vazio → 0. */
export function parseNumero(v: unknown): number {
  if (typeof v === 'number') return Number.isFinite(v) ? v : 0;
  if (v === null || v === undefined || v === '') return 0;
  let s = String(v).trim().replace(/R\$/gi, '').replace(/\s/g, '');
  if (!s) return 0;
  if (s.includes(',') && s.includes('.')) {
    s = s.lastIndexOf(',') > s.lastIndexOf('.')
      ? s.replace(/\./g, '').replace(',', '.')
      : s.replace(/,/g, '');
  } else if (s.includes(',')) {
    s = s.replace(/\./g, '').replace(',', '.');
  }
  const n = Number(s);
  return Number.isFinite(n) ? n : 0;
}

export function texto(v: unknown): string {
  return String(v ?? '').trim();
}

/** Maiúsculas sem acento: "Deduções" → "DEDUCOES". */
export function semAcento(v: unknown): string {
  return texto(v).toUpperCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
}

/** Nome canônico de coluna: "Vlr. Contábil " → "VLR._CONTABIL" (como o legado: sem acento, caixa alta, espaços → _). */
export function canon(v: unknown): string {
  return semAcento(v).replace(/\s+/g, '_');
}

/** Ordinal de um período 'AAAA/MM' ou 'AAAA-MM' (ano*12+mês); 0 se não reconhecer. */
export function periodoOrd(v: unknown): number {
  const m = String(v ?? '').match(/(\d{4})[/-](\d{1,2})/);
  return m ? Number(m[1]) * 12 + Number(m[2]) : 0;
}

export function ordenarPeriodos<T extends string>(arr: Iterable<T>): T[] {
  return [...arr].sort((a, b) => periodoOrd(a) - periodoOrd(b));
}

/** '2026/08' → 'Ago/26'. Outros formatos voltam como vieram. */
/** «2026-03-15» (ou data/hora ISO) → «15/03/2026»; vazio → `vazio`; outro formato volta como veio. */
export function dataBr(v: string | null | undefined, vazio = ''): string {
  if (!v) return vazio;
  const m = v.match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}/${m[2]}/${m[1]}` : v;
}

export function labelPeriodo(v: unknown): string {
  const s = texto(v);
  const m = s.match(/^(\d{4})[/-](\d{1,2})$/);
  if (!m) return s;
  const nomes = ['', 'Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez'];
  return `${nomes[Number(m[2])] ?? m[2]}/${m[1].slice(-2)}`;
}

/** Comparação de rótulos em pt-BR com números naturais ("CC 10" antes de "CC 9"). */
export function cmpPt(a: string, b: string): number {
  return a.localeCompare(b, 'pt-BR', { numeric: true, sensitivity: 'base' });
}

/** Baixa um texto como arquivo (CSV, JSON). */
export function baixarArquivo(nome: string, conteudo: string | Blob, tipo = 'application/octet-stream'): void {
  const blob = conteudo instanceof Blob ? conteudo : new Blob([conteudo], { type: tipo });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}
