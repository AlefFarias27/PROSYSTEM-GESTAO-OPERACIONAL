/**
 * Árvore do plano de contas (fechamento do balancete e as regras dele nos Cadastros). A tela mostra só os grupos,
 * até o nível 4 (fundo dos níveis contábeis, `tr.lvl1..4`). Dois cliques num grupo que tem contas do nível 5 (ou
 * Enter na linha) abrem a janela (`JanelaGrupo`) com essas contas. As colunas depois da conta vêm de quem usa.
 */
import type { ReactNode } from 'react';
import { Modal } from '../../../components/ui';
import { folhasDiretas, linhasGrupos, type NoArvore } from '../core/balancete';

interface Props {
  nos: NoArvore[];
  /** Dois cliques (ou Enter) num grupo com contas do nível 5. */
  onAbrir: (no: NoArvore) => void;
  /** Cabeçalhos das colunas depois de «Conta». */
  colunas: ReactNode;
  celulas: (no: NoArvore) => ReactNode;
  vazio: string;
}

export default function ArvoreBalancete({ nos, onAbrir, colunas, celulas, vazio }: Props) {
  const linhas = linhasGrupos(nos);
  return (
    <table className="t go-arvore">
      <thead><tr><th>Conta</th>{colunas}</tr></thead>
      <tbody>
        {linhas.map(({ no, profundidade }) => {
          const contas = folhasDiretas(no).length;
          return (
            <tr key={no.c.conta} className={`lvl${Math.min(no.c.nivel, 4)}${contas ? ' go-abre' : ''}`}
              onDoubleClick={contas ? () => onAbrir(no) : undefined}
              tabIndex={contas ? 0 : undefined} aria-haspopup={contas ? 'dialog' : undefined}
              onKeyDown={contas ? (e) => { if (e.key === 'Enter') { e.preventDefault(); onAbrir(no); } } : undefined}
              title={contas ? `Dois cliques abrem as ${contas} conta(s) do nível 5` : undefined}>
              <td className="go-conta-arv">
                <div className="tree-node" style={{ paddingLeft: profundidade * 16 }}>
                  {contas ? <span className="go-seta" aria-hidden>▸</span> : <span className="tree-spacer" />}
                  <span className="mono go-cod">{no.c.conta}</span>
                  <span className="tree-label">{no.c.descricao}</span>
                  {contas > 0 && <span className="hint go-qtd">{contas} conta{contas > 1 ? 's' : ''}</span>}
                </div>
              </td>
              {celulas(no)}
            </tr>
          );
        })}
        {!linhas.length && <tr><td className="empty-cell" colSpan={20}>{vazio}</td></tr>}
      </tbody>
    </table>
  );
}

interface JanelaProps {
  no: NoArvore;
  sub: string;
  colunas: ReactNode;
  celulas: (no: NoArvore) => ReactNode;
  /** Contas a destacar (as que batem com a busca). */
  destacar?: (no: NoArvore) => boolean;
  /** Acima da tabela (ex.: resumo do grupo). */
  topo?: ReactNode;
  onFechar: () => void;
}

/** Janela dos dois cliques: as contas do nível 5 de um grupo. */
export function JanelaGrupo({ no, sub, colunas, celulas, destacar, topo, onFechar }: JanelaProps) {
  const folhas = folhasDiretas(no);
  return (
    <Modal aberto largo titulo={`${no.c.conta} · ${no.c.descricao}`} sub={sub} onFechar={onFechar}
      rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      {topo}
      <div className="twrap tall">
        <table className="t go-arvore go-janela">
          <thead><tr><th>Conta</th>{colunas}</tr></thead>
          <tbody>
            {folhas.map((f) => (
              <tr key={`${f.empresa ?? ''}-${f.c.conta}`} className={destacar?.(f) ? 'go-achada' : undefined}>
                <td className="go-conta-arv">
                  <div className="tree-node">
                    <span className="mono go-cod">{f.c.conta}</span>
                    <span>{f.c.descricao}</span>
                    {f.c.reduzido && <span className="hint">({f.c.reduzido})</span>}
                  </div>
                </td>
                {celulas(f)}
              </tr>
            ))}
            {!folhas.length && <tr><td className="empty-cell" colSpan={20}>Nenhuma conta do nível 5 neste grupo.</td></tr>}
          </tbody>
        </table>
      </div>
    </Modal>
  );
}
