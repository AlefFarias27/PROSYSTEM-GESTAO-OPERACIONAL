/**
 * Gestão Operacional › Fechamento contábil: a árvore do plano de contas do Focco, no mês escolhido, com a
 * situação de cada conta analítica (OK, Em andamento, Não se aplica, Pendente de terceiros; sem marca = pendente).
 * Comentários valem para qualquer conta em qualquer situação; marcar Pendente de terceiros exige pelo menos um
 * (o motivo da pendência), e a conta guarda quando saiu dessa situação para outra. A tela mostra até o nível 4;
 * dois cliques num grupo abrem a janela com as contas do nível 5 dele, onde se marca. O grupo fica OK sozinho
 * quando tudo embaixo concluiu.
 * O plano de contas é um só das empresas do grupo Focco: mais de uma empresa pode ser escolhida ao mesmo tempo —
 * os grupos aparecem mesclados (um só, compartilhado) e, dentro deles, cada conta analítica aparece por empresa
 * (`mesclarArvoresPorEmpresa`, em core/balancete.ts).
 * Prazo (Nº dia útil do mês seguinte) e responsável vêm das regras em Utilitários › Gestão Operacional ›
 * Cadastros › Fechamento do balancete. Marca o responsável pela conta no mês ou o gestor; quem não é gestor vê
 * só as suas contas.
 */
import { useEffect, useState } from 'react';
import { MessageSquareText, RefreshCw, Save, Trash2 } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { CampoData, Modal, MultiSelect, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import ArvoreBalancete, { JanelaGrupo } from '../components/ArvoreBalancete';
import Comentarios from '../components/Comentarios';
import { Carregando, Prazo } from '../components/Comuns';
import {
  FILTRO_VAZIO, FILTROS_SITUACAO, ORIGEM, ROTULO_SITUACAO, SITUACOES_CONTA, acharNo, atrasada, bateBusca, competenciaAnterior,
  competenciaBr, filtrarArvore, filtroAtivo, mesclarArvoresPorEmpresa, montarArvore, situacaoConta, situacaoGrupo, somar,
  type FiltroBalancete, type FiltroSituacao, type NoArvore,
} from '../core/balancete';
import { dataBr } from '../core/situacao';
import type { Balancete, Comentario as ComentarioT, ContaBalancete, SituacaoConta } from '../core/tipos';
import { gestaoApi, mensagemErro } from '../services/gestaoApi';

const ROTULO_FILTRO_SITUACAO = Object.fromEntries(FILTROS_SITUACAO) as Record<FiltroSituacao, string>;

export default function BalancetePage() {
  return <div className="stack go"><Carregando><Fechamento /></Carregando></div>;
}

interface CarregamentoEmpresa { chave: string; empresaNome: string; dados: Balancete | null; erro: string }
interface Detalhe { empresa: string; empresaNome: string; conta: ContaBalancete }

function Fechamento() {
  const { contexto, escopo, nomeUsuario } = useGestao();
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [params] = useSearchParams();
  const todasEmpresas = contexto?.empresas ?? [];
  const [empresasSel, setEmpresasSel] = useState<string[]>(() => { const e = params.get('empresa'); return e ? e.split(',') : []; });
  const empresasAtivas = empresasSel.length ? empresasSel : (todasEmpresas[0] ? [todasEmpresas[0].chave] : []);
  const mostrarEmpresa = empresasAtivas.length > 1;
  const [competencia, setCompetencia] = useState(() => params.get('competencia') || competenciaAnterior());
  const [f, setF] = useState<FiltroBalancete>(() => {
    const responsavel = params.get('responsavel');
    const situacao = params.get('situacao');
    return {
      ...FILTRO_VAZIO, responsaveis: responsavel ? [responsavel] : [],
      situacoes: situacao ? situacao.split(',') as FiltroSituacao[] : [],
    };
  });
  const verResponsavel = !!contexto?.gestor && escopo === 'todos';
  const [carregamentos, setCarregamentos] = useState<Record<string, CarregamentoEmpresa>>({});
  const [grupo, setGrupo] = useState<string | null>(null);
  const [salvando, setSalvando] = useState<Set<string>>(() => new Set());
  const [detalhe, setDetalhe] = useState<Detalhe | null>(null);
  const [recarga, setRecarga] = useState(0);
  const [agindo, setAgindo] = useState(false);

  useEffect(() => {
    let vivo = true;
    empresasAtivas.forEach((emp) => {
      const nome = todasEmpresas.find((e) => e.chave === emp)?.nome ?? emp;
      const chave = `${emp}|${competencia}|${escopo}`;
      gestaoApi.balancete(emp, competencia, escopo)
        .then((dados) => { if (vivo) setCarregamentos((s) => ({ ...s, [emp]: { chave, empresaNome: nome, dados, erro: '' } })); })
        .catch((e) => { if (vivo) setCarregamentos((s) => ({ ...s, [emp]: { chave, empresaNome: nome, dados: null, erro: mensagemErro(e) } })); });
    });
    return () => { vivo = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [empresasAtivas.join(','), competencia, escopo, recarga]);

  const porEmpresa = empresasAtivas.map((emp) => {
    const chave = `${emp}|${competencia}|${escopo}`;
    const c = carregamentos[emp];
    const pronto = c?.chave === chave;
    return {
      empresa: emp, empresaNome: c?.empresaNome ?? todasEmpresas.find((e) => e.chave === emp)?.nome ?? emp,
      dados: pronto ? c.dados : null, erro: pronto ? c.erro : '', carregando: !pronto,
    };
  });
  const algumCarregando = porEmpresa.some((p) => p.carregando);
  const comErro = porEmpresa.filter((p) => p.erro);
  const arvore = mesclarArvoresPorEmpresa(porEmpresa.filter((p) => p.dados).map((p) => ({
    empresa: p.empresa, empresaNome: p.empresaNome, nos: montarArvore(p.dados!.contas),
  })));
  const visivel = filtrarArvore(arvore, f);
  const total = somar(arvore);
  const filtrando = filtroAtivo(f);
  // Prazo geral/calendário são globais (não por empresa) — pega de qualquer carregamento já pronto.
  const algumDado = porEmpresa.find((p) => p.dados)?.dados ?? null;
  const gerada = algumDado?.gerada ?? true;

  const podeMarcar = (c: ContaBalancete) => podeEditar && !!contexto && (contexto.gestor || c.responsavel === contexto.usuario);
  const noGrupo = grupo ? acharNo(arvore, grupo) : null;

  const ocultarCompetencia = async () => {
    if (!window.confirm(`Apagar a competência ${competenciaBr(competencia)}? A árvore do plano de contas deixa de aparecer aqui e na Visão Geral até você gerar de novo — nada é perdido (regras e situações já marcadas continuam guardadas).`)) return;
    setAgindo(true);
    try {
      await gestaoApi.ocultarCompetenciaBalancete(competencia);
      toast(`Competência ${competenciaBr(competencia)} apagada.`, 'ok');
      setRecarga((n) => n + 1);
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setAgindo(false);
    }
  };

  const gerarCompetencia = async () => {
    setAgindo(true);
    try {
      await gestaoApi.gerarCompetenciaBalancete(competencia);
      toast(`Competência ${competenciaBr(competencia)} gerada novamente.`, 'ok');
      setRecarga((n) => n + 1);
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setAgindo(false);
    }
  };

  const marcar = async (empresa: string, c: ContaBalancete, situacao: SituacaoConta): Promise<boolean> => {
    const k = `${empresa}|${c.conta}`;
    setSalvando((s) => new Set(s).add(k));
    try {
      const nova = await gestaoApi.marcar({ empresa, competencia, conta: c.conta, situacao });
      setCarregamentos((s) => {
        const atual = s[empresa];
        if (!atual?.dados) return s;
        return { ...s, [empresa]: { ...atual, dados: { ...atual.dados, contas: atual.dados.contas.map((x) => (x.conta === nova.conta ? nova : x)) } } };
      });
      return true;
    } catch (e) {
      toast(mensagemErro(e), 'err');
      return false;
    } finally {
      setSalvando((s) => { const n = new Set(s); n.delete(k); return n; });
    }
  };

  const atualizarTotalComentarios = (empresa: string, conta: string, totalComentarios: number) => {
    setCarregamentos((s) => {
      const atual = s[empresa];
      if (!atual?.dados) return s;
      return { ...s, [empresa]: { ...atual, dados: { ...atual.dados, contas: atual.dados.contas.map((x) => (x.conta === conta ? { ...x, totalComentarios } : x)) } } };
    });
  };

  const pct = total.total ? Math.round(((total.ok + total.na) / total.total) * 100) : 0;
  const cards: [string, string, string, boolean][] = [
    ['Contas', String(total.total), escopo === 'meus' ? 'sob a sua responsabilidade' : 'analíticas ativas no Focco', false],
    ['Concluídas', String(total.ok + total.na), `${pct}% · ${total.ok} OK, ${total.na} não se aplica`, false],
    ['Em andamento', String(total.andamento), 'marcadas em andamento', false],
    ['Pendentes', String(total.pendentes), 'sem marcação', false],
    ['Pendentes de terceiros', String(total.pendentesTerceiros), 'aguardando terceiros', false],
    ['Em atraso', String(total.atrasadas), 'em aberto com o prazo vencido', total.atrasadas > 0],
    ['Prazo geral', algumDado?.prazoGeral ? dataBr(algumDado.prazoGeral) : '—',
      algumDado?.diaUtilGeral ? `${algumDado.diaUtilGeral}º dia útil de ${competenciaBr(proximoMes(competencia))}` : 'defina nos Cadastros', false],
  ];

  const celulas = (no: NoArvore) => {
    if (no.c.nivel < 5 || no.filhos.length) {
      const r = no.resumo;
      const s = situacaoGrupo(r);
      const feitos = r.ok + r.na;
      return (
        <>
          {mostrarEmpresa && (
            <td className="hint">
              {r.empresas.length === 1 ? (porEmpresa.find((p) => p.empresa === r.empresas[0])?.empresaNome ?? r.empresas[0]) : `${r.empresas.length} empresas`}
            </td>
          )}
          <td className="go-resp-cel">{r.responsaveis.length === 1 ? nomeUsuario(r.responsaveis[0]) || <span className="hint">sem responsável</span>
            : <span className="hint">{r.responsaveis.length} responsáveis</span>}</td>
          <td>{r.proximoPrazo ? <Prazo data={r.proximoPrazo} /> : <span className="hint">—</span>}</td>
          <td>
            <div className="go-grupo-sit">
              <span className={`tag${s.tom === 'neutro' ? '' : ` ${s.tom}`}`}>{s.rotulo}</span>
              <span className="hint">{feitos} de {r.total}</span>
              {r.atrasadas > 0 && <span className="go-atraso">{r.atrasadas} em atraso</span>}
            </div>
            <div className="progress go-barra"><i style={{ width: `${r.total ? (feitos / r.total) * 100 : 0}%` }} /></div>
          </td>
          <td />
        </>
      );
    }
    const c = no.c;
    const empresaDaConta = no.empresa ?? empresasAtivas[0];
    const empresaNomeDaConta = no.empresaNome ?? '';
    const s = situacaoConta(c);
    const ocupado = salvando.has(`${empresaDaConta}|${c.conta}`);
    return (
      <>
        {mostrarEmpresa && <td className="go-emp">{empresaNomeDaConta}</td>}
        <td className="go-resp-cel">{c.responsavel ? nomeUsuario(c.responsavel) : <span className="hint">sem responsável</span>}</td>
        <td>{c.prazo ? <><Prazo data={c.prazo} fechado={c.situacao === 'ok' || c.situacao === 'na'} /><div className="hint">{c.diaUtil}º dia útil · {ORIGEM[c.origemPrazo]}</div></>
          : <span className="hint">sem prazo</span>}</td>
        <td>
          {podeMarcar(c) ? (
            <div className="seg go-marca" role="group" aria-label={`Situação de ${c.conta}`}>
              {SITUACOES_CONTA.map(([v, rot]) => (
                <button key={v} type="button" className={c.situacao === v ? 'on' : ''} disabled={ocupado} aria-pressed={c.situacao === v}
                  title={c.situacao === v ? 'Clique de novo para voltar a pendente' : rot}
                  onClick={() => { void marcar(empresaDaConta, c, c.situacao === v ? '' : v); }}>{rot}</button>
              ))}
            </div>
          ) : <span className={`tag${s.tom === 'neutro' ? '' : ` ${s.tom}`}`}>{s.rotulo}</span>}
          <div className="hint">
            {c.situacao ? `por ${nomeUsuario(c.marcadoPor)} em ${dataBr(c.marcadoEm)}` : atrasada(c) ? <span className="go-atraso">pendente · prazo vencido</span> : 'pendente'}
          </div>
        </td>
        <td className="go-acoes">
          <button type="button" className={`btn small ghost${c.totalComentarios ? ' on' : ''}`} onClick={() => setDetalhe({ empresa: empresaDaConta, empresaNome: empresaNomeDaConta, conta: c })}
            title="Comentários e detalhes da conta" aria-label={`Detalhes de ${c.conta}`}>
            <MessageSquareText size={13} strokeWidth={1.75} aria-hidden />
            {!!c.totalComentarios && <span className="go-bolha">{c.totalComentarios}</span>}
          </button>
        </td>
      </>
    );
  };

  const colunas = (
    <>
      {mostrarEmpresa && <th>Empresa</th>}
      <th>Responsável</th><th>Prazo</th><th>Situação</th><th />
    </>
  );

  return (
    <>
      <div className="filters go-filtros filtros-tela">
        <div className="field">
          <label>Empresa</label>
          <MultiSelect itens={todasEmpresas.map((e) => e.chave)} selecionados={empresasSel} onChange={setEmpresasSel}
            nome={['empresa', 'empresas']} formatar={(c) => todasEmpresas.find((e) => e.chave === c)?.nome ?? c}
            busca vazio={contexto?.aviso ? 'Focco indisponível' : 'Sem empresas'} />
        </div>
        <div className="field narrow">
          <label htmlFor="go-bal-comp">Competência</label>
          <CampoData id="go-bal-comp" className="input" tipo="month" value={competencia} onChange={setCompetencia} />
        </div>
        <div className="field narrow">
          <label>Situação</label>
          <MultiSelect itens={FILTROS_SITUACAO.map(([v]) => v).filter((v): v is Exclude<FiltroSituacao, ''> => !!v)}
            selecionados={f.situacoes} onChange={(situacoes) => setF({ ...f, situacoes: situacoes as FiltroSituacao[] })}
            nome={['situação', 'situações']} feminino formatar={(v) => ROTULO_FILTRO_SITUACAO[v as FiltroSituacao]} />
        </div>
        {verResponsavel && (
          <div className="field">
            <label>Responsável</label>
            <MultiSelect itens={['', ...(contexto?.usuarios ?? []).map((u) => u.username)]} selecionados={f.responsaveis}
              onChange={(responsaveis) => setF({ ...f, responsaveis })} nome={['responsável', 'responsáveis']}
              formatar={(u) => (u ? nomeUsuario(u) : 'Sem responsável')} busca vazio="Sem usuários" />
          </div>
        )}
        <div className="field go-busca">
          <label htmlFor="go-bal-busca">Buscar conta</label>
          <input id="go-bal-busca" className="input" type="search" placeholder="código, reduzido ou descrição" value={f.busca}
            onChange={(e) => setF({ ...f, busca: e.target.value })} />
        </div>
      </div>

      {comErro.map((p) => <div key={p.empresa} className="notice err">{mostrarEmpresa ? `${p.empresaNome}: ${p.erro}` : p.erro}</div>)}

      <div className="kpis go-kpis">
        {cards.map(([rot, v, apoio, alerta]) => (
          <div key={rot} className="kpi"><div className="k-l">{rot}</div><div className={`k-v${alerta ? ' neg' : ''}`}>{v}</div><div className="k-s">{apoio}</div></div>
        ))}
      </div>

      <div className="card tight">
        <div className="card-h">
          <div>
            <h2>Fechamento do balancete · {competenciaBr(competencia)}</h2>
            <div className="sub">
              {algumCarregando ? 'Lendo o plano de contas do Focco…'
                : !gerada ? 'Competência apagada — a árvore não aparece aqui nem na Visão Geral até você gerar de novo.'
                  : `${pct}% concluído${algumDado?.calendario ? ` · dias úteis pelo ${algumDado.calendario}` : ''}. Dois cliques num grupo abrem as contas do nível 5, onde se marca a situação; o grupo fica OK quando tudo embaixo concluiu.`}
            </div>
          </div>
          {!algumCarregando && podeEditar && (
            <div className="tools">
              {gerada ? (
                <button type="button" className="btn small danger" disabled={agindo} onClick={() => { void ocultarCompetencia(); }}>
                  <Trash2 size={13} strokeWidth={1.75} aria-hidden /> Apagar competência
                </button>
              ) : (
                <button type="button" className="btn small primary" disabled={agindo} onClick={() => { void gerarCompetencia(); }}>
                  <RefreshCw size={13} strokeWidth={1.75} aria-hidden /> Gerar competência
                </button>
              )}
            </div>
          )}
        </div>
        <div className="progress go-barra-geral"><i style={{ width: `${pct}%` }} /></div>
        <div className="twrap tall section-gap">
          <ArvoreBalancete nos={visivel} onAbrir={(no) => setGrupo(no.c.conta)} colunas={colunas} celulas={celulas}
            vazio={algumCarregando ? 'Carregando…' : !gerada ? 'Competência apagada — clique em "Gerar competência" para trazer a árvore de volta.'
              : comErro.length === porEmpresa.length ? 'Não foi possível ler o plano.'
                : filtrando ? 'Nenhuma conta com estes filtros.' : escopo === 'meus' ? 'Nenhuma conta sob a sua responsabilidade neste mês.' : 'Nenhuma conta analítica ativa no plano desta(s) empresa(s).'} />
        </div>
        <div className="foot-note">
          Prazo = Nº dia útil do mês seguinte à competência; prazo e responsável de cada conta são definidos (e podem mudar mês a mês) em
          Utilitários › Gestão Operacional › Cadastros › Fechamento do balancete. Clicar de novo na situação marcada volta a conta a pendente.
        </div>
      </div>

      {/* Uma janela por vez: o detalhe da conta abre por cima da lista do grupo e volta para ela ao fechar. */}
      {detalhe ? (
        <DetalheModal key={`${detalhe.empresa}-${detalhe.conta.conta}`} conta={detalhe.conta} empresa={detalhe.empresa} empresaNome={mostrarEmpresa ? detalhe.empresaNome : ''}
          podeMarcar={podeMarcar(detalhe.conta)} competencia={competencia}
          onFechar={() => setDetalhe(null)} onSalvar={(sit) => marcar(detalhe.empresa, detalhe.conta, sit)}
          onComentariosMudou={(total) => atualizarTotalComentarios(detalhe.empresa, detalhe.conta.conta, total)} />
      ) : noGrupo && (
        <JanelaGrupo no={noGrupo} onFechar={() => setGrupo(null)}
          sub={`Fechamento do balancete · ${competenciaBr(competencia)} · ${noGrupo.resumo.ok + noGrupo.resumo.na} de ${noGrupo.resumo.total} concluída(s)`
            + `${noGrupo.resumo.atrasadas ? ` · ${noGrupo.resumo.atrasadas} em atraso` : ''} · clicar de novo na situação marcada volta a pendente`}
          topo={(
            <div className="go-janela-topo">
              {(() => { const s = situacaoGrupo(noGrupo.resumo); return <span className={`tag${s.tom === 'neutro' ? '' : ` ${s.tom}`}`}>Grupo: {s.rotulo}</span>; })()}
              <div className="progress go-barra"><i style={{ width: `${noGrupo.resumo.total ? ((noGrupo.resumo.ok + noGrupo.resumo.na) / noGrupo.resumo.total) * 100 : 0}%` }} /></div>
            </div>
          )}
          colunas={colunas} celulas={celulas}
          destacar={(no) => bateBusca(no.c, f.busca)} />
      )}
    </>
  );
}

function proximoMes(c: string): string {
  const a = Number(c.slice(0, 4)); const m = Number(c.slice(5, 7));
  return m === 12 ? `${a + 1}-01` : `${a}-${String(m + 1).padStart(2, '0')}`;
}

interface DetalheProps {
  conta: ContaBalancete; empresa: string; empresaNome: string; podeMarcar: boolean; competencia: string;
  onFechar: () => void; onSalvar: (situacao: SituacaoConta) => Promise<boolean>;
  onComentariosMudou: (total: number) => void;
}

function DetalheModal({ conta, empresa, empresaNome, podeMarcar, competencia, onFechar, onSalvar, onComentariosMudou }: DetalheProps) {
  const { nomeUsuario } = useGestao();
  const [situacao, setSituacao] = useState<SituacaoConta>(conta.situacao);
  const [salvando, setSalvando] = useState(false);
  const [comentarios, setComentarios] = useState<ComentarioT[] | null>(null);
  const [erroComentarios, setErroComentarios] = useState('');

  useEffect(() => {
    let vivo = true;
    gestaoApi.comentariosBalancete(empresa, competencia, conta.conta)
      .then((l) => { if (vivo) setComentarios(l); })
      .catch((e) => { if (vivo) setErroComentarios(mensagemErro(e)); });
    return () => { vivo = false; };
  }, [empresa, competencia, conta.conta]);

  const totalComentarios = comentarios ? comentarios.length : conta.totalComentarios;
  const motivoFaltando = situacao === 'pendente_terceiros' && totalComentarios === 0;
  const salvar = async () => {
    if (motivoFaltando) return;
    setSalvando(true);
    if (await onSalvar(situacao)) onFechar(); else setSalvando(false);
  };

  const criar = async (texto: string, respostaA: number | null) => {
    const novo = await gestaoApi.criarComentarioBalancete(empresa, competencia, conta.conta, texto, respostaA);
    setComentarios((l) => { const nova = [...(l ?? []), novo]; onComentariosMudou(nova.length); return nova; });
    return true;
  };
  const editar = async (id: number, texto: string) => {
    const atualizado = await gestaoApi.editarComentarioBalancete(id, texto);
    setComentarios((l) => (l ?? []).map((c) => (c.id === id ? atualizado : c)));
    return true;
  };
  const excluir = async (id: number) => {
    await gestaoApi.excluirComentarioBalancete(id);
    setComentarios((l) => { const nova = (l ?? []).filter((c) => c.id !== id); onComentariosMudou(nova.length); return nova; });
    return true;
  };

  return (
    <Modal aberto largo titulo={`${conta.conta} · ${conta.descricao}`}
      sub={`${empresaNome ? `${empresaNome} · ` : ''}Fechamento do balancete · ${competenciaBr(competencia)}`} onFechar={onFechar}
      rodape={podeMarcar ? (
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || motivoFaltando} onClick={() => { void salvar(); }}>
            <Save size={14} strokeWidth={1.75} aria-hidden /> {salvando ? 'Salvando…' : 'Salvar'}
          </button>
        </>
      ) : <button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      <div className="fields go-form">
        <div className="field go-largo">
          <span className="go-rotulo">Situação</span>
          {podeMarcar ? (
            <div className="seg" role="group" aria-label="Situação">
              {(['', 'ok', 'andamento', 'na', 'pendente_terceiros'] as SituacaoConta[]).map((v) => (
                <button key={v || 'p'} type="button" className={situacao === v ? 'on' : ''} aria-pressed={situacao === v} onClick={() => setSituacao(v)}>
                  {ROTULO_SITUACAO[v]}
                </button>
              ))}
            </div>
          ) : <div>{ROTULO_SITUACAO[conta.situacao]}</div>}
          {motivoFaltando && <div className="hint go-atraso">Pendente de terceiros precisa de pelo menos um comentário com o motivo da pendência.</div>}
        </div>
        <div className="hint">
          Responsável: {conta.responsavel ? `${nomeUsuario(conta.responsavel)} (${ORIGEM[conta.origemResponsavel]})` : 'sem responsável'} ·
          Prazo: {conta.prazo ? `${dataBr(conta.prazo)} (${conta.diaUtil}º dia útil, ${ORIGEM[conta.origemPrazo]})` : 'sem prazo'}
          {conta.situacao && ` · Marcado por ${nomeUsuario(conta.marcadoPor)} em ${dataBr(conta.marcadoEm)}`}
          {conta.pendenciaResolvidaEm && ` · Pendência de terceiros resolvida em ${dataBr(conta.pendenciaResolvidaEm)}`}
        </div>
        <div className="field go-largo">
          <span className="go-rotulo">Comentários</span>
          <Comentarios comentarios={comentarios} erro={erroComentarios} podeComentar={podeMarcar}
            onCriar={criar} onEditar={editar} onExcluir={excluir} />
        </div>
      </div>
    </Modal>
  );
}
