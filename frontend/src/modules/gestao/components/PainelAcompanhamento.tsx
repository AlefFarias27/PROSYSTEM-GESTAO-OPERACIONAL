/**
 * Painel de Acompanhamento da Visão Geral: "onde está cada registro" — funil de etapas (marcos) com contador
 * em cada uma, alertas e visão consolidada + por empresa. Um painel por domínio (Atividades/Ocorrências,
 * Fechamento do balancete, Certificados digitais, Processos Tramita, Intimações fiscais); filtro de empresa e
 * competência é único, da Visão Geral (`VisaoGeralPage`), e desce por prop — Certificados/Processos/
 * Intimações não têm competência (prazo corrido, não recorrência mensal), só empresa.
 */
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Modal } from '../../../components/ui';
import { useGestao } from '../GestaoContext';
import { Prazo, SituacaoTag } from './Comuns';
import { competenciaBr } from '../core/balancete';
import {
  situacaoCertificado, situacaoIntimacao, situacaoOcorrencia, situacaoProcesso,
} from '../core/situacao';
import {
  SITUACOES_INTIMACAO, SITUACOES_PROCESSO, type Certificado, type Intimacao, type Processo, type ResumoBalancete,
  type SituacaoIntimacao, type SituacaoProcesso,
} from '../core/tipos';
import type { Ocorrencia, SituacaoOcorrencia } from '../core/tiposPlanejamento';
import { gestaoApi } from '../services/gestaoApi';

type Tom = 'ok' | 'warn' | 'err' | 'neutro';
interface Etapa { rotulo: string; valor: number; tom: Tom }

/** Monta a URL da tela de origem já filtrada (empresa/situação aceitam vários valores separados por vírgula). */
function linkFiltro(rota: string, params: Record<string, string>): string {
  const u = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => { if (v) u.set(k, v); });
  const qs = u.toString();
  return qs ? `${rota}?${qs}` : rota;
}

/** Número clicável de uma célula da tabela por empresa — leva para a tela de origem já filtrada. */
function NumLink({ to, negativo, children }: { to: string; negativo?: boolean; children: number }) {
  return (
    <td className={`num${negativo && children ? ' cell-neg' : ''}`}>
      <Link className="go-num-link" to={to}>{children}</Link>
    </td>
  );
}

/** Duplo clique numa bolinha abre o popup com a lista daquela etapa (`onAbrir`, índice em `etapas`). */
function Marcos({ etapas, onAbrir }: { etapas: Etapa[]; onAbrir?: (indice: number) => void }) {
  return (
    <div className="go-marcos">
      {etapas.map((e, i) => (
        <div key={e.rotulo} className="go-marco">
          <div className="go-marco-topo">
            <span className="go-marco-linha" style={i === 0 ? { visibility: 'hidden' } : undefined} />
            <span className={`go-marco-pt ${e.tom}${onAbrir ? ' go-marco-clicavel' : ''}`}
              onDoubleClick={onAbrir ? () => onAbrir(i) : undefined}
              title={onAbrir ? 'Duplo clique para ver a lista' : undefined}>{e.valor}</span>
            <span className="go-marco-linha" style={i === etapas.length - 1 ? { visibility: 'hidden' } : undefined} />
          </div>
          <div className="go-marco-rotulo">{e.rotulo}</div>
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- Atividades/Ocorrências ----
const FECHADAS_OK = new Set<SituacaoOcorrencia>(['concluida', 'nao_aplicavel']);

const FILTROS_ETAPA_ATIV: ((o: Ocorrencia) => boolean)[] = [
  (o) => o.situacao === 'pendente',
  (o) => o.situacao === 'em_andamento',
  (o) => o.situacao === 'aguardando_setor',
  (o) => o.situacao === 'pendente_liberacao',
  (o) => FECHADAS_OK.has(o.situacao),
  (o) => o.atrasada,
];

export function PainelAtividades(
  { ocorrencias, empresas, competencia, responsaveis }: {
    ocorrencias: Ocorrencia[] | null; empresas: string[]; competencia: string; responsaveis: string[];
  },
) {
  const { nomeEmpresa, nomeUsuario } = useGestao();
  const [etapaAberta, setEtapaAberta] = useState<number | null>(null);

  const doMes = useMemo(() => (ocorrencias ?? []).filter((o) => o.competenciaReferencia === competencia
    && (!empresas.length || empresas.includes(o.empresa))
    && (!responsaveis.length || responsaveis.includes(o.responsavel))), [ocorrencias, competencia, empresas, responsaveis]);
  const canceladas = doMes.filter((o) => o.situacao === 'cancelada').length;
  const filtradas = useMemo(() => doMes.filter((o) => o.situacao !== 'cancelada'), [doMes]);

  const total = filtradas.length;
  const concluidas = filtradas.filter((o) => FECHADAS_OK.has(o.situacao)).length;
  const atrasadas = filtradas.filter((o) => o.atrasada).length;
  const pct = total ? Math.round((concluidas / total) * 100) : 0;
  const etapas: Etapa[] = [
    { rotulo: 'Pendente', valor: filtradas.filter((o) => o.situacao === 'pendente').length, tom: 'neutro' },
    { rotulo: 'Em andamento', valor: filtradas.filter((o) => o.situacao === 'em_andamento').length, tom: 'neutro' },
    { rotulo: 'Aguardando setor', valor: filtradas.filter((o) => o.situacao === 'aguardando_setor').length, tom: 'warn' },
    { rotulo: 'Aguardando liberação', valor: filtradas.filter((o) => o.situacao === 'pendente_liberacao').length, tom: 'warn' },
    { rotulo: 'Concluída', valor: concluidas, tom: 'ok' },
    { rotulo: 'Em atraso', valor: atrasadas, tom: 'err' },
  ];
  const revisaoPendente = filtradas.filter((o) => o.revisaoObrigatoria && o.revisaoStatus === 'pendente').length;
  const itensModal = etapaAberta === null ? [] : filtradas.filter(FILTROS_ETAPA_ATIV[etapaAberta]);

  const porEmpresa = useMemo(() => {
    const m = new Map<string, { empresaNome: string; total: number; pendente: number; andamento: number; aguardando: number; concluida: number; atrasadas: number }>();
    filtradas.forEach((o) => {
      const r = m.get(o.empresa) ?? { empresaNome: o.empresaNome, total: 0, pendente: 0, andamento: 0, aguardando: 0, concluida: 0, atrasadas: 0 };
      r.total += 1;
      if (o.situacao === 'pendente') r.pendente += 1;
      else if (o.situacao === 'em_andamento') r.andamento += 1;
      else if (o.situacao === 'aguardando_setor' || o.situacao === 'pendente_liberacao') r.aguardando += 1;
      else if (FECHADAS_OK.has(o.situacao)) r.concluida += 1;
      if (o.atrasada) r.atrasadas += 1;
      m.set(o.empresa, r);
    });
    return [...m.entries()].sort((a, b) => nomeEmpresa(a[0], a[1].empresaNome).localeCompare(nomeEmpresa(b[0], b[1].empresaNome)));
  }, [filtradas, nomeEmpresa]);
  const linkAtiv = (empresa: string, extra: Record<string, string> = {}) => linkFiltro('/gestao/ocorrencias', { empresa, competencia, ...extra });
  const todasEmpresas = porEmpresa.map(([e]) => e).join(',');

  return (
    <div className="card tight section-gap go-painel">
      <div className="card-h">
        <div>
          <h2>Atividades e ocorrências</h2>
          <div className="go-panel-pct">
            {total ? <><strong>{pct}%</strong> concluído — {concluidas} de {total} ocorrência(s){canceladas ? ` · ${canceladas} cancelada(s)` : ''}</>
              : 'Nenhuma ocorrência nesta competência.'}
          </div>
          <div className="sub">Onde está cada ocorrência, por competência de referência.</div>
        </div>
      </div>

      <Marcos etapas={etapas} onAbrir={setEtapaAberta} />

      {(atrasadas > 0 || revisaoPendente > 0) && (
        <div className="notice warn section-gap">
          {atrasadas > 0 && <div>{atrasadas} ocorrência(s) em atraso.</div>}
          {revisaoPendente > 0 && <div>{revisaoPendente} revisão(ões) pendente(s) do gestor.</div>}
        </div>
      )}

      {porEmpresa.length > 0 && (
        <div className="twrap section-gap">
          <table className="t">
            <thead>
              <tr><th>Empresa</th><th className="num">Total</th><th className="num">Pendente</th><th className="num">Em andamento</th>
                <th className="num">Aguardando</th><th className="num">Concluída</th><th className="num">Em atraso</th></tr>
            </thead>
            <tbody>
              {porEmpresa.map(([empresa, r]) => (
                <tr key={empresa}>
                  <td className="go-emp">{nomeEmpresa(empresa, r.empresaNome)}</td>
                  <NumLink to={linkAtiv(empresa)}>{r.total}</NumLink>
                  <NumLink to={linkAtiv(empresa, { situacao: 'pendente' })}>{r.pendente}</NumLink>
                  <NumLink to={linkAtiv(empresa, { situacao: 'em_andamento' })}>{r.andamento}</NumLink>
                  <NumLink to={linkAtiv(empresa, { situacao: 'aguardando_setor,pendente_liberacao' })}>{r.aguardando}</NumLink>
                  <NumLink to={linkAtiv(empresa, { situacao: 'concluida,nao_aplicavel' })}>{r.concluida}</NumLink>
                  <NumLink to={linkAtiv(empresa, { atraso: '1' })} negativo>{r.atrasadas}</NumLink>
                </tr>
              ))}
              {porEmpresa.length > 1 && (
                <tr className="go-total">
                  <td className="go-emp">Consolidado</td>
                  <NumLink to={linkAtiv(todasEmpresas)}>{total}</NumLink>
                  <NumLink to={linkAtiv(todasEmpresas, { situacao: 'pendente' })}>{etapas[0].valor}</NumLink>
                  <NumLink to={linkAtiv(todasEmpresas, { situacao: 'em_andamento' })}>{etapas[1].valor}</NumLink>
                  <NumLink to={linkAtiv(todasEmpresas, { situacao: 'aguardando_setor,pendente_liberacao' })}>{etapas[2].valor + etapas[3].valor}</NumLink>
                  <NumLink to={linkAtiv(todasEmpresas, { situacao: 'concluida,nao_aplicavel' })}>{concluidas}</NumLink>
                  <NumLink to={linkAtiv(todasEmpresas, { atraso: '1' })} negativo>{atrasadas}</NumLink>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {etapaAberta !== null && (
        <Modal aberto largo titulo={etapas[etapaAberta].rotulo} onFechar={() => setEtapaAberta(null)}
          sub={`${itensModal.length} ocorrência(s) · ${competenciaBr(competencia)}.`}>
          <div className="twrap tall">
            <table className="t">
              <thead><tr><th>Empresa</th><th>Atividade</th><th>Responsável</th><th>Prazo interno</th><th>Situação</th></tr></thead>
              <tbody>
                {itensModal.map((o) => (
                  <tr key={o.id}>
                    <td className="go-emp">{nomeEmpresa(o.empresa, o.empresaNome)}</td>
                    <td className="go-titulo">{o.modeloNome}</td>
                    <td>{nomeUsuario(o.responsavel)}</td>
                    <td><Prazo data={o.prazoInternoEfetivo} fechado={FECHADAS_OK.has(o.situacao)} /></td>
                    <td><SituacaoTag s={situacaoOcorrencia(o)} /></td>
                  </tr>
                ))}
                {!itensModal.length && <tr><td className="empty-cell" colSpan={5}>Nenhuma ocorrência.</td></tr>}
              </tbody>
            </table>
          </div>
        </Modal>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- Balancete ----
interface Totais { total: number; concluidas: number; andamento: number; pendentes: number; pendentesTerceiros: number; atrasadas: number }
const TOTAIS_ZERO: Totais = { total: 0, concluidas: 0, andamento: 0, pendentes: 0, pendentesTerceiros: 0, atrasadas: 0 };
const somaTotais = (a: Totais, b: Totais): Totais => ({
  total: a.total + b.total, concluidas: a.concluidas + b.concluidas, andamento: a.andamento + b.andamento,
  pendentes: a.pendentes + b.pendentes, pendentesTerceiros: a.pendentesTerceiros + b.pendentesTerceiros, atrasadas: a.atrasadas + b.atrasadas,
});

type LinhaBal = { empresa: string; empresaNome: string; responsavel: string; proximoPrazo: string } & Totais;
const CAMPO_ETAPA_BAL: (keyof Totais)[] = ['pendentes', 'andamento', 'pendentesTerceiros', 'concluidas', 'atrasadas'];
const FILTROS_ETAPA_BAL: ((r: LinhaBal) => boolean)[] = CAMPO_ETAPA_BAL.map((campo) => (r: LinhaBal) => r[campo] > 0);

export function PainelBalancete(
  { empresas, competencia, responsaveis }: { empresas: string[]; competencia: string; responsaveis: string[] },
) {
  const { escopo, nomeEmpresa, nomeUsuario } = useGestao();
  const [resumo, setResumo] = useState<ResumoBalancete | null>(null);
  const [etapaAberta, setEtapaAberta] = useState<number | null>(null);

  useEffect(() => {
    let vivo = true;
    gestaoApi.resumoBalancete(competencia, escopo)
      .then((r) => { if (vivo) setResumo(r); })
      .catch(() => { if (vivo) setResumo(null); });
    return () => { vivo = false; };
  }, [competencia, escopo]);

  const linhas: LinhaBal[] = useMemo(() => (resumo?.empresas ?? [])
    .filter((e) => !empresas.length || empresas.includes(e.empresa))
    .flatMap((e) => e.porResponsavel.map((r) => ({ empresa: e.empresa, empresaNome: e.empresaNome, ...r })))
    .filter((r) => !responsaveis.length || responsaveis.includes(r.responsavel)), [resumo, empresas, responsaveis]);
  const porEmpresa = useMemo(() => {
    const m = new Map<string, { empresaNome: string; t: Totais }>();
    linhas.forEach((r) => {
      const atual = m.get(r.empresa) ?? { empresaNome: r.empresaNome, t: TOTAIS_ZERO };
      m.set(r.empresa, { empresaNome: atual.empresaNome, t: somaTotais(atual.t, r) });
    });
    return [...m.entries()].map(([empresa, v]) => ({ empresa, empresaNome: v.empresaNome, ...v.t }));
  }, [linhas]);
  const total = porEmpresa.reduce(somaTotais, TOTAIS_ZERO);
  const linkBal = (empresa: string, situacao?: string) => linkFiltro('/gestao/contabeis', { empresa, competencia, situacao: situacao ?? '' });
  const todasEmpresas = porEmpresa.map((e) => e.empresa).join(',');

  const etapas: Etapa[] = [
    { rotulo: 'Pendente', valor: total.pendentes, tom: 'neutro' },
    { rotulo: 'Em andamento', valor: total.andamento, tom: 'neutro' },
    { rotulo: 'Pendente de terceiros', valor: total.pendentesTerceiros, tom: 'warn' },
    { rotulo: 'Concluída', valor: total.concluidas, tom: 'ok' },
    { rotulo: 'Em atraso', valor: total.atrasadas, tom: 'err' },
  ];
  const pct = total.total ? Math.round((total.concluidas / total.total) * 100) : 0;
  const itensModal = etapaAberta === null ? [] : linhas.filter(FILTROS_ETAPA_BAL[etapaAberta]);

  return (
    <div className="card tight section-gap go-painel">
      <div className="card-h">
        <div>
          <h2>Fechamento do balancete</h2>
          <div className={`go-panel-pct${resumo?.gerada === false ? ' warn' : ''}`}>
            {resumo?.gerada === false ? `Competência ${competenciaBr(competencia)} apagada — gere de novo no Fechamento contábil.`
              : total.total ? <><strong>{pct}%</strong> concluído — {total.concluidas} de {total.total} conta(s)</> : 'Nenhuma conta nesta competência.'}
          </div>
          <div className="sub">Onde está cada conta, por competência.</div>
        </div>
      </div>

      <Marcos etapas={etapas} onAbrir={setEtapaAberta} />

      {(total.atrasadas > 0 || total.pendentesTerceiros > 0) && (
        <div className="notice warn section-gap">
          {total.atrasadas > 0 && <div>{total.atrasadas} conta(s) em atraso.</div>}
          {total.pendentesTerceiros > 0 && <div>{total.pendentesTerceiros} conta(s) pendente(s) de terceiros.</div>}
        </div>
      )}

      {porEmpresa.length > 0 && (
        <div className="twrap section-gap">
          <table className="t">
            <thead>
              <tr><th>Empresa</th><th className="num">Total</th><th className="num">Pendente</th><th className="num">Em andamento</th>
                <th className="num">Pendente de terceiros</th><th className="num">Concluída</th><th className="num">Em atraso</th></tr>
            </thead>
            <tbody>
              {porEmpresa.map((e) => (
                <tr key={e.empresa}>
                  <td className="go-emp">{nomeEmpresa(e.empresa, e.empresaNome)}</td>
                  <NumLink to={linkBal(e.empresa)}>{e.total}</NumLink>
                  <NumLink to={linkBal(e.empresa, 'pendente')}>{e.pendentes}</NumLink>
                  <NumLink to={linkBal(e.empresa, 'andamento')}>{e.andamento}</NumLink>
                  <NumLink to={linkBal(e.empresa, 'pendente_terceiros')}>{e.pendentesTerceiros}</NumLink>
                  <NumLink to={linkBal(e.empresa, 'ok,na')}>{e.concluidas}</NumLink>
                  <NumLink to={linkBal(e.empresa, 'atraso')} negativo>{e.atrasadas}</NumLink>
                </tr>
              ))}
              {porEmpresa.length > 1 && (
                <tr className="go-total">
                  <td className="go-emp">Consolidado</td>
                  <NumLink to={linkBal(todasEmpresas)}>{total.total}</NumLink>
                  <NumLink to={linkBal(todasEmpresas, 'pendente')}>{total.pendentes}</NumLink>
                  <NumLink to={linkBal(todasEmpresas, 'andamento')}>{total.andamento}</NumLink>
                  <NumLink to={linkBal(todasEmpresas, 'pendente_terceiros')}>{total.pendentesTerceiros}</NumLink>
                  <NumLink to={linkBal(todasEmpresas, 'ok,na')}>{total.concluidas}</NumLink>
                  <NumLink to={linkBal(todasEmpresas, 'atraso')} negativo>{total.atrasadas}</NumLink>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {etapaAberta !== null && (
        <Modal aberto largo titulo={etapas[etapaAberta].rotulo} onFechar={() => setEtapaAberta(null)}
          sub={`${itensModal.length} registro(s) · ${competenciaBr(competencia)}.`}>
          <div className="twrap tall">
            <table className="t">
              <thead><tr><th>Empresa</th><th>Responsável</th><th className="num">Quantidade</th><th>Próximo prazo</th></tr></thead>
              <tbody>
                {itensModal.map((r) => (
                  <tr key={`${r.empresa}-${r.responsavel}`}>
                    <td className="go-emp">{nomeEmpresa(r.empresa, r.empresaNome)}</td>
                    <td>{nomeUsuario(r.responsavel)}</td>
                    <td className="num">{r[CAMPO_ETAPA_BAL[etapaAberta]]}</td>
                    <td><Prazo data={r.proximoPrazo} /></td>
                  </tr>
                ))}
                {!itensModal.length && <tr><td className="empty-cell" colSpan={4}>Nenhum registro.</td></tr>}
              </tbody>
            </table>
          </div>
        </Modal>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- Certificados digitais ----
const FILTROS_ETAPA_CERT: ((c: Certificado) => boolean)[] = [
  (c) => situacaoCertificado(c).rotulo === 'Vigente',
  (c) => situacaoCertificado(c).rotulo === 'A vencer',
  (c) => situacaoCertificado(c).rotulo === 'Vencido',
];

export function PainelCertificados({ empresas, responsaveis }: { empresas: string[]; responsaveis: string[] }) {
  const { registros, nomeEmpresa, nomeUsuario } = useGestao();
  const [etapaAberta, setEtapaAberta] = useState<number | null>(null);

  const filtradas = useMemo(() => (registros?.certificados ?? []).filter((c) => (!empresas.length || empresas.includes(c.empresa))
    && (!responsaveis.length || responsaveis.includes(c.responsavel))), [registros, empresas, responsaveis]);
  const total = filtradas.length;
  const vigentes = filtradas.filter(FILTROS_ETAPA_CERT[0]).length;
  const aVencer = filtradas.filter(FILTROS_ETAPA_CERT[1]).length;
  const vencidos = filtradas.filter(FILTROS_ETAPA_CERT[2]).length;
  const pct = total ? Math.round((vigentes / total) * 100) : 0;
  const etapas: Etapa[] = [
    { rotulo: 'Vigente', valor: vigentes, tom: 'ok' },
    { rotulo: 'A vencer', valor: aVencer, tom: 'warn' },
    { rotulo: 'Vencido', valor: vencidos, tom: 'err' },
  ];
  const itensModal = etapaAberta === null ? [] : filtradas.filter(FILTROS_ETAPA_CERT[etapaAberta]);

  const porEmpresa = useMemo(() => {
    const m = new Map<string, { empresaNome: string; total: number; vigente: number; aVencer: number; vencido: number }>();
    filtradas.forEach((c) => {
      const r = m.get(c.empresa) ?? { empresaNome: c.empresaNome, total: 0, vigente: 0, aVencer: 0, vencido: 0 };
      r.total += 1;
      const rot = situacaoCertificado(c).rotulo;
      if (rot === 'Vigente') r.vigente += 1; else if (rot === 'A vencer') r.aVencer += 1; else r.vencido += 1;
      m.set(c.empresa, r);
    });
    return [...m.entries()].sort((a, b) => nomeEmpresa(a[0], a[1].empresaNome).localeCompare(nomeEmpresa(b[0], b[1].empresaNome)));
  }, [filtradas, nomeEmpresa]);
  const linkCert = (empresa: string, situacao?: string) => linkFiltro('/gestao/certificados', { empresa, situacao: situacao ?? '' });
  const todasEmpresas = porEmpresa.map(([e]) => e).join(',');

  return (
    <div className="card tight section-gap go-painel">
      <div className="card-h">
        <div>
          <h2>Certificados digitais</h2>
          <div className="go-panel-pct">
            {total ? <><strong>{pct}%</strong> vigente — {vigentes} de {total} certificado(s)</> : 'Nenhum certificado cadastrado.'}
          </div>
          <div className="sub">Onde está cada certificado, pela validade.</div>
        </div>
      </div>

      <Marcos etapas={etapas} onAbrir={setEtapaAberta} />

      {vencidos > 0 && <div className="notice warn section-gap">{vencidos} certificado(s) vencido(s).</div>}

      {porEmpresa.length > 0 && (
        <div className="twrap section-gap">
          <table className="t">
            <thead>
              <tr><th>Empresa</th><th className="num">Total</th><th className="num">Vigente</th><th className="num">A vencer</th><th className="num">Vencido</th></tr>
            </thead>
            <tbody>
              {porEmpresa.map(([empresa, r]) => (
                <tr key={empresa}>
                  <td className="go-emp">{nomeEmpresa(empresa, r.empresaNome)}</td>
                  <NumLink to={linkCert(empresa)}>{r.total}</NumLink>
                  <NumLink to={linkCert(empresa, 'Vigente')}>{r.vigente}</NumLink>
                  <NumLink to={linkCert(empresa, 'A vencer')}>{r.aVencer}</NumLink>
                  <NumLink to={linkCert(empresa, 'Vencido')} negativo>{r.vencido}</NumLink>
                </tr>
              ))}
              {porEmpresa.length > 1 && (
                <tr className="go-total">
                  <td className="go-emp">Consolidado</td>
                  <NumLink to={linkCert(todasEmpresas)}>{total}</NumLink>
                  <NumLink to={linkCert(todasEmpresas, 'Vigente')}>{vigentes}</NumLink>
                  <NumLink to={linkCert(todasEmpresas, 'A vencer')}>{aVencer}</NumLink>
                  <NumLink to={linkCert(todasEmpresas, 'Vencido')} negativo>{vencidos}</NumLink>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {etapaAberta !== null && (
        <Modal aberto largo titulo={etapas[etapaAberta].rotulo} onFechar={() => setEtapaAberta(null)} sub={`${itensModal.length} certificado(s).`}>
          <div className="twrap tall">
            <table className="t">
              <thead><tr><th>Empresa</th><th>Certificado</th><th>Tipo</th><th>Responsável</th><th>Validade</th><th>Situação</th></tr></thead>
              <tbody>
                {itensModal.map((c) => (
                  <tr key={c.id}>
                    <td className="go-emp">{nomeEmpresa(c.empresa, c.empresaNome)}</td>
                    <td className="go-titulo">{c.nome}</td>
                    <td>{c.tipo}</td>
                    <td>{nomeUsuario(c.responsavel)}</td>
                    <td><Prazo data={c.validade} /></td>
                    <td><SituacaoTag s={situacaoCertificado(c)} /></td>
                  </tr>
                ))}
                {!itensModal.length && <tr><td className="empty-cell" colSpan={6}>Nenhum certificado.</td></tr>}
              </tbody>
            </table>
          </div>
        </Modal>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- Processos Tramita ----
const SITUACAO_PROCESSO_TOM: Record<SituacaoProcesso, Tom> = {
  'Em andamento': 'neutro', 'Aguardando retorno': 'warn', Concluído: 'ok', Arquivado: 'ok',
};
const FILTROS_ETAPA_PROC: ((p: Processo) => boolean)[] = [
  ...SITUACOES_PROCESSO.map((s) => (p: Processo) => p.situacao === s),
  (p) => situacaoProcesso(p).atrasado,
];

export function PainelProcessos({ empresas, responsaveis }: { empresas: string[]; responsaveis: string[] }) {
  const { registros, nomeEmpresa, nomeUsuario } = useGestao();
  const [etapaAberta, setEtapaAberta] = useState<number | null>(null);

  const filtradas = useMemo(() => (registros?.processos ?? []).filter((p) => (!empresas.length || empresas.includes(p.empresa))
    && (!responsaveis.length || responsaveis.includes(p.responsavel))), [registros, empresas, responsaveis]);
  const total = filtradas.length;
  const concluidos = filtradas.filter((p) => p.situacao === 'Concluído' || p.situacao === 'Arquivado').length;
  const atrasados = filtradas.filter((p) => situacaoProcesso(p).atrasado).length;
  const pct = total ? Math.round((concluidos / total) * 100) : 0;
  const etapas: Etapa[] = [
    ...SITUACOES_PROCESSO.map((s): Etapa => ({ rotulo: s, valor: filtradas.filter((p) => p.situacao === s).length, tom: SITUACAO_PROCESSO_TOM[s] })),
    { rotulo: 'Em atraso', valor: atrasados, tom: 'err' },
  ];
  const itensModal = etapaAberta === null ? [] : filtradas.filter(FILTROS_ETAPA_PROC[etapaAberta]);

  const porEmpresa = useMemo(() => {
    const m = new Map<string, { empresaNome: string; total: number; contagem: Record<SituacaoProcesso, number>; atrasados: number }>();
    filtradas.forEach((p) => {
      const r = m.get(p.empresa) ?? {
        empresaNome: p.empresaNome, total: 0,
        contagem: { 'Em andamento': 0, 'Aguardando retorno': 0, Concluído: 0, Arquivado: 0 }, atrasados: 0,
      };
      r.total += 1;
      r.contagem[p.situacao] += 1;
      if (situacaoProcesso(p).atrasado) r.atrasados += 1;
      m.set(p.empresa, r);
    });
    return [...m.entries()].sort((a, b) => nomeEmpresa(a[0], a[1].empresaNome).localeCompare(nomeEmpresa(b[0], b[1].empresaNome)));
  }, [filtradas, nomeEmpresa]);
  const linkProc = (empresa: string, extra: Record<string, string> = {}) => linkFiltro('/gestao/tramita', { empresa, ...extra });
  const todasEmpresas = porEmpresa.map(([e]) => e).join(',');

  return (
    <div className="card tight section-gap go-painel">
      <div className="card-h">
        <div>
          <h2>Processos Tramita</h2>
          <div className="go-panel-pct">
            {total ? <><strong>{pct}%</strong> concluído — {concluidos} de {total} processo(s)</> : 'Nenhum processo cadastrado.'}
          </div>
          <div className="sub">Onde está cada processo.</div>
        </div>
      </div>

      <Marcos etapas={etapas} onAbrir={setEtapaAberta} />

      {atrasados > 0 && <div className="notice warn section-gap">{atrasados} processo(s) em atraso.</div>}

      {porEmpresa.length > 0 && (
        <div className="twrap section-gap">
          <table className="t">
            <thead>
              <tr>
                <th>Empresa</th><th className="num">Total</th>
                {SITUACOES_PROCESSO.map((s) => <th key={s} className="num">{s}</th>)}
                <th className="num">Em atraso</th>
              </tr>
            </thead>
            <tbody>
              {porEmpresa.map(([empresa, r]) => (
                <tr key={empresa}>
                  <td className="go-emp">{nomeEmpresa(empresa, r.empresaNome)}</td>
                  <NumLink to={linkProc(empresa)}>{r.total}</NumLink>
                  {SITUACOES_PROCESSO.map((s) => (
                    <NumLink key={s} to={linkProc(empresa, { situacao: s })}>{r.contagem[s]}</NumLink>
                  ))}
                  <NumLink to={linkProc(empresa, { prazo: 'vencidos' })} negativo>{r.atrasados}</NumLink>
                </tr>
              ))}
              {porEmpresa.length > 1 && (
                <tr className="go-total">
                  <td className="go-emp">Consolidado</td>
                  <NumLink to={linkProc(todasEmpresas)}>{total}</NumLink>
                  {SITUACOES_PROCESSO.map((s) => (
                    <NumLink key={s} to={linkProc(todasEmpresas, { situacao: s })}>{etapas.find((e) => e.rotulo === s)?.valor ?? 0}</NumLink>
                  ))}
                  <NumLink to={linkProc(todasEmpresas, { prazo: 'vencidos' })} negativo>{atrasados}</NumLink>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {etapaAberta !== null && (
        <Modal aberto largo titulo={etapas[etapaAberta].rotulo} onFechar={() => setEtapaAberta(null)} sub={`${itensModal.length} processo(s).`}>
          <div className="twrap tall">
            <table className="t">
              <thead><tr><th>Empresa</th><th>Processo</th><th>Responsável</th><th>Prazo</th><th>Situação</th></tr></thead>
              <tbody>
                {itensModal.map((p) => (
                  <tr key={p.id}>
                    <td className="go-emp">{nomeEmpresa(p.empresa, p.empresaNome)}</td>
                    <td className="go-titulo">{p.numero} · {p.assunto}</td>
                    <td>{nomeUsuario(p.responsavel)}</td>
                    <td><Prazo data={p.prazo} fechado={!situacaoProcesso(p).aberto} /></td>
                    <td><SituacaoTag s={situacaoProcesso(p)} /></td>
                  </tr>
                ))}
                {!itensModal.length && <tr><td className="empty-cell" colSpan={5}>Nenhum processo.</td></tr>}
              </tbody>
            </table>
          </div>
        </Modal>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- Intimações fiscais ----
const SITUACAO_INTIMACAO_TOM: Record<SituacaoIntimacao, Tom> = {
  'Em análise': 'warn', 'Em atendimento': 'neutro', Respondida: 'ok', Arquivada: 'ok',
};
const FILTROS_ETAPA_INT: ((i: Intimacao) => boolean)[] = [
  ...SITUACOES_INTIMACAO.map((s) => (i: Intimacao) => i.situacao === s),
  (i) => situacaoIntimacao(i).atrasado,
];

export function PainelIntimacoes({ empresas, responsaveis }: { empresas: string[]; responsaveis: string[] }) {
  const { registros, nomeEmpresa, nomeUsuario } = useGestao();
  const [etapaAberta, setEtapaAberta] = useState<number | null>(null);

  const filtradas = useMemo(() => (registros?.intimacoes ?? []).filter((i) => (!empresas.length || empresas.includes(i.empresa))
    && (!responsaveis.length || responsaveis.includes(i.responsavel))), [registros, empresas, responsaveis]);
  const total = filtradas.length;
  const concluidas = filtradas.filter((i) => i.situacao === 'Respondida' || i.situacao === 'Arquivada').length;
  const atrasadas = filtradas.filter((i) => situacaoIntimacao(i).atrasado).length;
  const pct = total ? Math.round((concluidas / total) * 100) : 0;
  const etapas: Etapa[] = [
    ...SITUACOES_INTIMACAO.map((s): Etapa => ({ rotulo: s, valor: filtradas.filter((i) => i.situacao === s).length, tom: SITUACAO_INTIMACAO_TOM[s] })),
    { rotulo: 'Em atraso', valor: atrasadas, tom: 'err' },
  ];
  const itensModal = etapaAberta === null ? [] : filtradas.filter(FILTROS_ETAPA_INT[etapaAberta]);

  const porEmpresa = useMemo(() => {
    const m = new Map<string, { empresaNome: string; total: number; contagem: Record<SituacaoIntimacao, number>; atrasadas: number }>();
    filtradas.forEach((i) => {
      const r = m.get(i.empresa) ?? {
        empresaNome: i.empresaNome, total: 0,
        contagem: { 'Em análise': 0, 'Em atendimento': 0, Respondida: 0, Arquivada: 0 }, atrasadas: 0,
      };
      r.total += 1;
      r.contagem[i.situacao] += 1;
      if (situacaoIntimacao(i).atrasado) r.atrasadas += 1;
      m.set(i.empresa, r);
    });
    return [...m.entries()].sort((a, b) => nomeEmpresa(a[0], a[1].empresaNome).localeCompare(nomeEmpresa(b[0], b[1].empresaNome)));
  }, [filtradas, nomeEmpresa]);
  const linkInt = (empresa: string, extra: Record<string, string> = {}) => linkFiltro('/gestao/intimacoes', { empresa, ...extra });
  const todasEmpresas = porEmpresa.map(([e]) => e).join(',');

  return (
    <div className="card tight section-gap go-painel">
      <div className="card-h">
        <div>
          <h2>Intimações fiscais</h2>
          <div className="go-panel-pct">
            {total ? <><strong>{pct}%</strong> concluído — {concluidas} de {total} intimação(ões)</> : 'Nenhuma intimação cadastrada.'}
          </div>
          <div className="sub">Onde está cada intimação.</div>
        </div>
      </div>

      <Marcos etapas={etapas} onAbrir={setEtapaAberta} />

      {atrasadas > 0 && <div className="notice warn section-gap">{atrasadas} intimação(ões) em atraso.</div>}

      {porEmpresa.length > 0 && (
        <div className="twrap section-gap">
          <table className="t">
            <thead>
              <tr>
                <th>Empresa</th><th className="num">Total</th>
                {SITUACOES_INTIMACAO.map((s) => <th key={s} className="num">{s}</th>)}
                <th className="num">Em atraso</th>
              </tr>
            </thead>
            <tbody>
              {porEmpresa.map(([empresa, r]) => (
                <tr key={empresa}>
                  <td className="go-emp">{nomeEmpresa(empresa, r.empresaNome)}</td>
                  <NumLink to={linkInt(empresa)}>{r.total}</NumLink>
                  {SITUACOES_INTIMACAO.map((s) => (
                    <NumLink key={s} to={linkInt(empresa, { situacao: s })}>{r.contagem[s]}</NumLink>
                  ))}
                  <NumLink to={linkInt(empresa, { prazo: 'vencidos' })} negativo>{r.atrasadas}</NumLink>
                </tr>
              ))}
              {porEmpresa.length > 1 && (
                <tr className="go-total">
                  <td className="go-emp">Consolidado</td>
                  <NumLink to={linkInt(todasEmpresas)}>{total}</NumLink>
                  {SITUACOES_INTIMACAO.map((s) => (
                    <NumLink key={s} to={linkInt(todasEmpresas, { situacao: s })}>{etapas.find((e) => e.rotulo === s)?.valor ?? 0}</NumLink>
                  ))}
                  <NumLink to={linkInt(todasEmpresas, { prazo: 'vencidos' })} negativo>{atrasadas}</NumLink>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {etapaAberta !== null && (
        <Modal aberto largo titulo={etapas[etapaAberta].rotulo} onFechar={() => setEtapaAberta(null)} sub={`${itensModal.length} intimação(ões).`}>
          <div className="twrap tall">
            <table className="t">
              <thead><tr><th>Empresa</th><th>Intimação</th><th>Responsável</th><th>Prazo</th><th>Situação</th></tr></thead>
              <tbody>
                {itensModal.map((i) => (
                  <tr key={i.id}>
                    <td className="go-emp">{nomeEmpresa(i.empresa, i.empresaNome)}</td>
                    <td className="go-titulo">{i.orgao} {i.numero} · {i.assunto}</td>
                    <td>{nomeUsuario(i.responsavel)}</td>
                    <td><Prazo data={i.prazo} fechado={!situacaoIntimacao(i).aberto} /></td>
                    <td><SituacaoTag s={situacaoIntimacao(i)} /></td>
                  </tr>
                ))}
                {!itensModal.length && <tr><td className="empty-cell" colSpan={5}>Nenhuma intimação.</td></tr>}
              </tbody>
            </table>
          </div>
        </Modal>
      )}
    </div>
  );
}
