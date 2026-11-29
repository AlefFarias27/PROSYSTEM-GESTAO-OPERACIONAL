/**
 * Visão geral da Gestão Operacional: indicadores, prazos vencidos e dos próximos 30 dias de todos os tipos e,
 * para o gestor vendo todos os registros, as pendências por responsável. Tudo respeita a visão da pessoa
 * (a API só devolve o que ela pode ver). O fechamento do balancete entra pelo mês anterior ao atual, uma linha
 * por empresa e responsável com contas em aberto.
 */
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useGestao } from '../GestaoContext';
import { Carregando, Prazo, SituacaoTag } from '../components/Comuns';
import { competenciaAnterior, competenciaBr } from '../core/balancete';
import {
  diasAte, situacaoAtividade, situacaoCertificado, situacaoIntimacao, situacaoProcesso, type Situacao,
} from '../core/situacao';
import type { ResumoBalancete } from '../core/tipos';
import { gestaoApi } from '../services/gestaoApi';

type Tipo = 'Balancete contábil' | 'Certificado digital' | 'Obrigação fiscal' | 'Processo Tramita' | 'Intimação fiscal';
const ROTA: Record<Tipo, string> = {
  'Balancete contábil': '/gestao/contabeis', 'Certificado digital': '/gestao/certificados', 'Obrigação fiscal': '/gestao/fiscais',
  'Processo Tramita': '/gestao/tramita', 'Intimação fiscal': '/gestao/intimacoes',
};

interface Item { chave: string; tipo: Tipo; titulo: string; empresa: string; empresaNome: string; responsavel: string; prazo: string; s: Situacao }

export default function VisaoGeralPage() {
  return <div className="stack go"><Carregando><Painel /></Carregando></div>;
}

function Painel() {
  const { contexto, registros, escopo, nomeUsuario, nomeEmpresa } = useGestao();
  const [empresa, setEmpresa] = useState('');
  const [responsavel, setResponsavel] = useState('');
  const [tipo, setTipo] = useState('');
  const [competencia] = useState(competenciaAnterior);
  const [resumo, setResumo] = useState<ResumoBalancete | null>(null);
  const verResponsavel = !!contexto?.gestor && registros?.escopo === 'todos';

  useEffect(() => {
    let vivo = true;
    gestaoApi.resumoBalancete(competencia, escopo)
      .then((r) => { if (vivo) setResumo(r); })
      .catch(() => { if (vivo) setResumo(null); });
    return () => { vivo = false; };
  }, [competencia, escopo]);

  const itens = useMemo<Item[]>(() => {
    if (!registros) return [];
    const balancete = (resumo?.empresas ?? []).flatMap((e) => e.porResponsavel.filter((r) => r.total > r.concluidas).map((r): Item => {
      const n = diasAte(r.proximoPrazo);
      const s: Situacao = r.atrasadas ? { rotulo: `${r.atrasadas} em atraso`, tom: 'err', aberto: true, atrasado: false }
        : n !== null && n <= 7 ? { rotulo: 'A vencer', tom: 'warn', aberto: true, atrasado: false }
          : { rotulo: r.andamento ? 'Em andamento' : 'Pendente', tom: 'neutro', aberto: true, atrasado: false };
      return {
        chave: `b${e.empresa}-${r.responsavel}`, tipo: 'Balancete contábil',
        titulo: `Balancete ${competenciaBr(resumo?.competencia ?? '')} · ${r.total - r.concluidas} de ${r.total} contas em aberto`,
        empresa: e.empresa, empresaNome: e.empresaNome, responsavel: r.responsavel, prazo: r.proximoPrazo, s,
      };
    }));
    return [
      ...balancete,
      ...registros.certificados.map((c) => ({ chave: `c${c.id}`, tipo: 'Certificado digital' as Tipo, titulo: `${c.nome} (${c.tipo})`, empresa: c.empresa, empresaNome: c.empresaNome, responsavel: c.responsavel, prazo: c.validade, s: situacaoCertificado(c) })),
      ...registros.atividades.map((a) => ({
        chave: `a${a.id}`, tipo: 'Obrigação fiscal' as Tipo, titulo: a.obrigacaoNome ? `${a.obrigacaoNome} · ${a.descricao}` : a.descricao,
        empresa: a.empresa, empresaNome: a.empresaNome, responsavel: a.responsavel, prazo: a.proximoVencimento, s: situacaoAtividade(a),
      })),
      ...registros.processos.map((p) => ({ chave: `p${p.id}`, tipo: 'Processo Tramita' as Tipo, titulo: `${p.numero} · ${p.assunto}`, empresa: p.empresa, empresaNome: p.empresaNome, responsavel: p.responsavel, prazo: p.prazo, s: situacaoProcesso(p) })),
      ...registros.intimacoes.map((i) => ({ chave: `i${i.id}`, tipo: 'Intimação fiscal' as Tipo, titulo: `${i.orgao} ${i.numero} · ${i.assunto}`, empresa: i.empresa, empresaNome: i.empresaNome, responsavel: i.responsavel, prazo: i.prazo, s: situacaoIntimacao(i) })),
    ];
  }, [registros, resumo]);

  const doFiltro = itens.filter((i) => (!empresa || i.empresa === empresa) && (!responsavel || i.responsavel === responsavel) && (!tipo || i.tipo === tipo));
  const abertos = doFiltro.filter((i) => i.s.aberto && i.prazo);
  const atencao = abertos.filter((i) => (diasAte(i.prazo) ?? 99) <= 30).sort((a, b) => a.prazo.localeCompare(b.prazo));
  const vencidos = abertos.filter((i) => (diasAte(i.prazo) ?? 0) < 0).length;
  const em7 = abertos.filter((i) => { const n = diasAte(i.prazo) ?? 99; return n >= 0 && n <= 7; }).length;
  const conta = (t: Tipo) => doFiltro.filter((i) => i.tipo === t);
  const certAtencao = conta('Certificado digital').filter((i) => i.s.tom !== 'ok').length;
  const fiscAtraso = conta('Obrigação fiscal').filter((i) => i.s.atrasado).length;
  const processosAbertos = [...conta('Processo Tramita'), ...conta('Intimação fiscal')].filter((i) => i.s.aberto).length;
  const bal = (resumo?.empresas ?? []).filter((e) => !empresa || e.empresa === empresa).flatMap((e) => e.porResponsavel)
    .filter((r) => (!responsavel || r.responsavel === responsavel) && (!tipo || tipo === 'Balancete contábil'));
  const balAtraso = bal.reduce((n, r) => n + r.atrasadas, 0);
  const balTotal = bal.reduce((n, r) => n + r.total, 0);
  const balFeitas = bal.reduce((n, r) => n + r.concluidas, 0);

  const porResp = new Map<string, { atraso: number; semana: number; abertos: number }>();
  abertos.forEach((i) => {
    const r = porResp.get(i.responsavel) ?? { atraso: 0, semana: 0, abertos: 0 };
    const n = diasAte(i.prazo) ?? 99;
    r.abertos += 1;
    if (n < 0) r.atraso += 1; else if (n <= 7) r.semana += 1;
    porResp.set(i.responsavel, r);
  });
  const porResponsavel = [...porResp.entries()].sort((a, b) => b[1].atraso - a[1].atraso || b[1].abertos - a[1].abertos);

  const cards: [string, number, string, string, boolean][] = [
    ['Prazos vencidos', vencidos, 'em todos os tipos', '', vencidos > 0],
    ['Vencem em até 7 dias', em7, 'abertos', '', false],
    [`Balancete ${competenciaBr(competencia)}: contas em atraso`, balAtraso, `${balFeitas} de ${balTotal} contas concluídas`, '/gestao/contabeis', balAtraso > 0],
    ['Certificados vencidos ou a vencer', certAtencao, `de ${conta('Certificado digital').length} certificados`, '/gestao/certificados', certAtencao > 0],
    ['Obrigações fiscais em atraso', fiscAtraso, `de ${conta('Obrigação fiscal').length} rotinas`, '/gestao/fiscais', fiscAtraso > 0],
    ['Processos e intimações em aberto', processosAbertos, 'Tramita e intimações', '/gestao/intimacoes', false],
  ];

  return (
    <>
      <div className="filters go-filtros filtros-tela">
        <div className="field">
          <label htmlFor="go-vg-emp">Empresa</label>
          <select id="go-vg-emp" className="select" value={empresa} onChange={(e) => setEmpresa(e.target.value)}>
            <option value="">Todas</option>
            {(contexto?.empresas ?? []).map((e) => <option key={e.chave} value={e.chave}>{e.nome}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="go-vg-tipo">Tipo</label>
          <select id="go-vg-tipo" className="select" value={tipo} onChange={(e) => setTipo(e.target.value)}>
            <option value="">Todos</option>
            {(Object.keys(ROTA) as Tipo[]).map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </div>
        {verResponsavel && (
          <div className="field">
            <label htmlFor="go-vg-resp">Responsável</label>
            <select id="go-vg-resp" className="select" value={responsavel} onChange={(e) => setResponsavel(e.target.value)}>
              <option value="">Todos</option>
              {(contexto?.usuarios ?? []).map((u) => <option key={u.username} value={u.username}>{u.nome}</option>)}
            </select>
          </div>
        )}
        <div className="spacer" />
        <span className="hint">{registros?.escopo === 'todos' ? 'Todos os registros' : 'Só os registros em que você é o responsável'}</span>
      </div>

      <div className="kpis go-kpis">
        {cards.map(([rot, n, apoio, rota, alerta]) => {
          const corpo = (
            <>
              <div className="k-l">{rot}</div>
              <div className={`k-v${alerta ? ' neg' : ''}`}>{n}</div>
              <div className="k-s">{apoio}</div>
            </>
          );
          return rota ? <Link key={rot} to={rota} className="kpi go-kpi-link">{corpo}</Link> : <div key={rot} className="kpi">{corpo}</div>;
        })}
      </div>

      <div className={verResponsavel ? 'go-duas' : ''}>
        <div className="card tight">
          <div className="card-h"><div><h2>Prazos vencidos e dos próximos 30 dias</h2><div className="sub">{atencao.length} registro(s) em aberto, do mais antigo para o mais novo.</div></div></div>
          <div className="twrap tall">
            <table className="t">
              <thead><tr><th>Registro</th><th>Empresa</th><th>Responsável</th><th>Prazo</th><th>Situação</th></tr></thead>
              <tbody>
                {atencao.map((i) => (
                  <tr key={i.chave}>
                    <td className="go-titulo"><Link to={ROTA[i.tipo]}>{i.titulo}</Link><div className="hint">{i.tipo}</div></td>
                    <td className="go-emp">{nomeEmpresa(i.empresa, i.empresaNome)}</td>
                    <td>{nomeUsuario(i.responsavel)}</td>
                    <td><Prazo data={i.prazo} /></td>
                    <td><SituacaoTag s={i.s} /></td>
                  </tr>
                ))}
                {!atencao.length && <tr><td className="empty-cell" colSpan={5}>Nenhum prazo vencido ou nos próximos 30 dias.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
        {verResponsavel && (
          <div className="card tight">
            <div className="card-h"><div><h2>Pendências por responsável</h2><div className="sub">Registros em aberto com prazo.</div></div></div>
            <div className="twrap">
              <table className="t">
                <thead><tr><th>Responsável</th><th className="num">Em atraso</th><th className="num">Até 7 dias</th><th className="num">Em aberto</th></tr></thead>
                <tbody>
                  {porResponsavel.map(([r, n]) => (
                    <tr key={r} className="go-clicavel" onClick={() => setResponsavel(r)} title="Filtrar por este responsável">
                      <td>{nomeUsuario(r)}</td>
                      <td className={`num${n.atraso ? ' cell-neg' : ''}`}>{n.atraso}</td>
                      <td className="num">{n.semana}</td>
                      <td className="num">{n.abertos}</td>
                    </tr>
                  ))}
                  {!porResponsavel.length && <tr><td className="empty-cell" colSpan={4}>Sem pendências.</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
