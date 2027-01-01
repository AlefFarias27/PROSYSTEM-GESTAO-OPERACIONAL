/**
 * Utilitários › Gestão Operacional › Cadastros › Fechamento do balancete (gestor): o prazo geral (Nº dia útil
 * do mês seguinte, com o calendário de dias não úteis de Utilitários › Gestão Operacional › Calendário) e, na árvore do plano, o
 * prazo e o responsável de cada conta ou grupo. Tudo vale a partir de uma competência, então o responsável pode
 * mudar de um mês para o outro sem mexer nos meses anteriores.
 */
import { useEffect, useMemo, useState } from 'react';
import { Pencil, Save, Trash2 } from 'lucide-react';
import { CampoData, Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import ArvoreBalancete, { JanelaGrupo } from './ArvoreBalancete';
import {
  ORIGEM, acharNo, bateBusca, competenciaAnterior, competenciaBr, filtrarArvore, montarArvore, type NoArvore,
} from '../core/balancete';
import { dataBr } from '../core/situacao';
import type { Balancete, ContaBalancete, PrazoBalancete, RegrasBalancete as Regras, ResponsavelBalancete } from '../core/tipos';
import { gestaoApi, mensagemErro } from '../services/gestaoApi';

const DIAS = Array.from({ length: 22 }, (_, i) => i + 1);

/** A regra mais recente que já vale na competência. */
function vigente<T extends { competencia: string }>(lista: T[], competencia: string): T | undefined {
  return lista.filter((r) => r.competencia <= competencia).sort((a, b) => b.competencia.localeCompare(a.competencia))[0];
}

export default function RegrasBalancete() {
  const { contexto, nomeUsuario } = useGestao();
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const empresas = contexto?.empresas ?? [];
  const [empresaSel, setEmpresaSel] = useState('');
  const empresa = empresaSel || empresas[0]?.chave || '';
  const [competencia, setCompetencia] = useState(competenciaAnterior);
  const [versao, setVersao] = useState(0);
  const [regras, setRegras] = useState<Regras | null>(null);
  const [bal, setBal] = useState<{ chave: string; dados: Balancete | null; erro: string }>({ chave: '', dados: null, erro: '' });
  const [busca, setBusca] = useState('');
  // Grupo aberto na janela (dois cliques).
  const [grupo, setGrupo] = useState<string | null>(null);
  const [alvo, setAlvo] = useState<ContaBalancete | null>(null);
  const recarregar = () => setVersao((v) => v + 1);

  useEffect(() => {
    let vivo = true;
    gestaoApi.regrasBalancete().then((r) => { if (vivo) setRegras(r); }).catch((e) => { if (vivo) toast(mensagemErro(e), 'err'); });
    return () => { vivo = false; };
  }, [versao, toast]);

  const chave = `${empresa}|${competencia}|${versao}`;
  useEffect(() => {
    if (!empresa) return undefined;
    let vivo = true;
    const k = `${empresa}|${competencia}|${versao}`;
    gestaoApi.balancete(empresa, competencia, 'todos')
      .then((dados) => { if (vivo) setBal({ chave: k, dados, erro: '' }); })
      .catch((e) => { if (vivo) setBal({ chave: k, dados: null, erro: mensagemErro(e) }); });
    return () => { vivo = false; };
  }, [empresa, competencia, versao]);

  // Mantém os dados anteriores enquanto relê depois de gravar (a árvore não pisca).
  const dados = bal.dados && (bal.chave === chave || bal.chave.startsWith(`${empresa}|${competencia}|`)) ? bal.dados : null;
  const arvore = useMemo(() => montarArvore(dados?.contas ?? []), [dados]);
  const visivel = useMemo(() => filtrarArvore(arvore, { busca, situacoes: [], responsaveis: [] }), [arvore, busca]);
  const noGrupo = grupo ? acharNo(arvore, grupo) : null;
  const gerais = (regras?.prazos ?? []).filter((p) => !p.conta).sort((a, b) => b.competencia.localeCompare(a.competencia));
  const nomeCal = (id: string) => (id ? regras?.calendarios.find((c) => c.id === id)?.nome ?? id : 'o que cobre o mês');

  const propria = (conta: string) => {
    const p = vigente((regras?.prazos ?? []).filter((x) => x.conta === conta), competencia);
    const r = vigente((regras?.responsaveis ?? []).filter((x) => x.conta === conta && x.empresa === empresa), competencia)
      ?? vigente((regras?.responsaveis ?? []).filter((x) => x.conta === conta && !x.empresa), competencia);
    return { p, r };
  };

  const celulas = (no: NoArvore) => {
    const { p, r } = propria(no.c.conta);
    const folha = no.c.nivel === 5 && !no.filhos.length;
    const { dias, responsaveis } = no.resumo;
    const herdado = (texto: string) => <span className="hint go-herdado">{texto}</span>;
    const prazo = p && p.diaUtil ? <span className="tag">{p.diaUtil}º dia útil</span>
      : folha ? (no.c.diaUtil ? herdado(`${no.c.diaUtil}º dia útil (${ORIGEM[no.c.origemPrazo]})`) : herdado('sem prazo'))
        : dias.length === 1 ? herdado(`${dias[0]}º dia útil (herdado)`) : dias.length ? herdado('varia nas contas de baixo') : herdado('sem prazo');
    const resp = r && r.responsavel ? <span className="tag">{nomeUsuario(r.responsavel)}{r.empresa ? '' : ' · todas as empresas'}</span>
      : folha ? (no.c.responsavel ? herdado(`${nomeUsuario(no.c.responsavel)} (${ORIGEM[no.c.origemResponsavel]})`) : <span className="go-atraso">sem responsável</span>)
        : responsaveis.length === 1 ? (responsaveis[0] ? herdado(`${nomeUsuario(responsaveis[0])} (herdado)`) : <span className="go-atraso">sem responsável</span>)
          : herdado(`${responsaveis.length} responsáveis nas contas de baixo`);
    return (
      <>
        <td>{prazo}</td>
        <td className="go-resp-cel">{resp}</td>
        <td className="go-acoes">
          <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setAlvo(no.c)}>
            <Pencil size={13} strokeWidth={1.75} aria-hidden /> Definir
          </button>
        </td>
      </>
    );
  };

  return (
    <div className="stack">
      <ApagarRegrasCompetencia podeEditar={podeEditar} onApagado={recarregar} />

      <PrazoGeral gerais={gerais} regras={regras} dados={dados} competencia={competencia} podeEditar={podeEditar}
        nomeCal={nomeCal} onSalvo={recarregar} />

      <div className="card tight">
        <div className="card-h">
          <div>
            <h2>Prazo e responsável por conta</h2>
            <div className="sub">
              Defina no grupo (vale para todas as contas de baixo) ou na conta; dois cliques num grupo abrem as contas do nível 5.
              Com etiqueta, a regra definida na própria linha; em cinza, o que vale por herança. Vale a partir da competência escolhida.
            </div>
          </div>
        </div>
        <div className="filters go-filtros">
          <div className="field">
            <label htmlFor="go-rb-emp">Empresa</label>
            <select id="go-rb-emp" className="select" value={empresa} onChange={(e) => setEmpresaSel(e.target.value)}>
              {!empresas.length && <option value="">{contexto?.aviso ? 'Focco indisponível' : 'Sem empresas'}</option>}
              {empresas.map((e) => <option key={e.chave} value={e.chave}>{e.nome}</option>)}
            </select>
          </div>
          <div className="field narrow">
            <label htmlFor="go-rb-comp">Competência</label>
            <CampoData id="go-rb-comp" className="input" tipo="month" value={competencia} onChange={setCompetencia} />
          </div>
          <div className="field go-busca">
            <label htmlFor="go-rb-busca">Buscar conta</label>
            <input id="go-rb-busca" className="input" type="search" placeholder="código, reduzido ou descrição" value={busca} onChange={(e) => setBusca(e.target.value)} />
          </div>
        </div>
        <div className="twrap tall">
          <ArvoreBalancete nos={visivel} onAbrir={(no) => setGrupo(no.c.conta)}
            colunas={<><th>Prazo</th><th>Responsável</th><th /></>} celulas={celulas}
            vazio={bal.erro && bal.chave === chave ? bal.erro : !dados ? 'Lendo o plano de contas do Focco…' : 'Nenhuma conta encontrada.'} />
        </div>
      </div>

      {/* Uma janela por vez: «Definir» de uma conta abre por cima da lista do grupo e volta para ela ao fechar. */}
      {alvo && regras ? (
        <RegraContaModal conta={alvo} empresa={empresa} empresaNome={empresas.find((e) => e.chave === empresa)?.nome ?? empresa}
          competencia={competencia} regras={regras} onSalvo={recarregar} onFechar={() => setAlvo(null)} />
      ) : noGrupo && (
        <JanelaGrupo no={noGrupo} onFechar={() => setGrupo(null)}
          sub={`Prazo e responsável das contas do nível 5 em ${competenciaBr(competencia)} · «Definir» grava a regra da conta`}
          colunas={<><th>Prazo</th><th>Responsável</th><th /></>} celulas={celulas} destacar={(no) => bateBusca(no.c, busca)} />
      )}
    </div>
  );
}

// ---------------------------------------------------------------- apagar regras de uma competência ----
function ApagarRegrasCompetencia({ podeEditar, onApagado }: { podeEditar: boolean; onApagado: () => void }) {
  const { toast } = useToast();
  const [competencia, setCompetencia] = useState('');
  const [apagando, setApagando] = useState(false);

  const apagar = async () => {
    if (!competencia) return;
    if (!window.confirm(`Apagar TODAS as regras de prazo e responsável cadastradas em ${competenciaBr(competencia)}? As situações já marcadas não são afetadas. Esta ação não pode ser desfeita.`)) return;
    setApagando(true);
    try {
      const r = await gestaoApi.excluirRegrasCompetenciaBalancete(competencia);
      const total = r.prazosRemovidos + r.responsaveisRemovidos;
      toast(total
        ? `${total} regra(s) removida(s) (${r.prazosRemovidos} de prazo, ${r.responsaveisRemovidos} de responsável).`
        : `Nenhuma regra cadastrada exatamente em ${competenciaBr(competencia)} — o prazo/responsável mostrado no balancete pode vir de uma competência anterior (vigência); apagar aqui não muda esse valor.`,
        total ? 'ok' : 'info');
      onApagado();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setApagando(false);
    }
  };

  return (
    <div className="card tight">
      <div className="card-h">
        <div>
          <h2>Apagar regras de uma competência</h2>
          <div className="sub">
            Remove de uma vez todos os prazos e responsáveis (geral ou por conta) cadastrados exatamente no mês
            escolhido — útil para desfazer um lote cadastrado errado. Não mexe nas situações já marcadas.
          </div>
        </div>
      </div>
      <div className="row" style={{ alignItems: 'flex-end' }}>
        <div className="field" style={{ maxWidth: 170 }}>
          <label htmlFor="go-apagar-comp">Competência</label>
          <CampoData id="go-apagar-comp" className="input" tipo="month" value={competencia} onChange={setCompetencia} />
        </div>
        <div className="field">
          <button type="button" className="btn danger" disabled={!podeEditar || apagando || !competencia}
            onClick={() => { void apagar(); }}>
            <Trash2 size={14} strokeWidth={1.75} aria-hidden /> {apagando ? 'Apagando…' : 'Apagar regras desta competência'}
          </button>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- prazo geral ----
interface PrazoGeralProps {
  gerais: PrazoBalancete[]; regras: Regras | null; dados: Balancete | null; competencia: string; podeEditar: boolean;
  nomeCal: (id: string) => string; onSalvo: () => void;
}

function PrazoGeral({ gerais, regras, dados, competencia, podeEditar, nomeCal, onSalvo }: PrazoGeralProps) {
  const { nomeUsuario } = useGestao();
  const { toast } = useToast();
  const [aPartir, setAPartir] = useState(competencia);
  const [dia, setDia] = useState('5');
  const [cal, setCal] = useState('');
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await gestaoApi.gravarPrazoBalancete({ conta: '', competencia: aPartir, diaUtil: Number(dia), calendario: cal });
      toast(`Prazo geral: ${dia}º dia útil a partir de ${competenciaBr(aPartir)}.`, 'ok');
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };
  const excluir = async (p: PrazoBalancete) => {
    if (!window.confirm(`Excluir o prazo geral que vale a partir de ${competenciaBr(p.competencia)}?`)) return;
    try {
      await gestaoApi.excluirPrazoBalancete(p.id);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <div className="card">
      <div className="card-h">
        <div>
          <h2>Prazo geral do fechamento do balancete</h2>
          <div className="sub">
            {dados?.diaUtilGeral
              ? <>Em {competenciaBr(competencia)}: <b>{dados.diaUtilGeral}º dia útil</b> do mês seguinte → <b>{dataBr(dados.prazoGeral)}</b>{dados.calendario ? ` (${dados.calendario})` : ''}.</>
              : <>Sem prazo geral em {competenciaBr(competencia)}: cadastre abaixo.</>}
            {' '}As contas sem regra própria seguem este prazo.
          </div>
        </div>
      </div>
      <div className="fields go-prazo-geral">
        <div className="field narrow">
          <label htmlFor="go-pg-comp">A partir de</label>
          <input id="go-pg-comp" className="input" type="month" value={aPartir} onChange={(e) => setAPartir(e.target.value)} disabled={!podeEditar} />
        </div>
        <div className="field narrow">
          <label htmlFor="go-pg-dia">Dia útil do mês seguinte</label>
          <select id="go-pg-dia" className="select" value={dia} onChange={(e) => setDia(e.target.value)} disabled={!podeEditar}>
            {DIAS.map((d) => <option key={d} value={d}>{d}º dia útil</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="go-pg-cal">Calendário de dias não úteis</label>
          <select id="go-pg-cal" className="select" value={cal} onChange={(e) => setCal(e.target.value)} disabled={!podeEditar}>
            <option value="">O que cobre o mês (Utilitários › Calendário)</option>
            {(regras?.calendarios ?? []).map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
          </select>
        </div>
        <div className="field go-pg-botao">
          <button type="button" className="btn primary" disabled={!podeEditar || salvando || !/^\d{4}-\d{2}$/.test(aPartir)} onClick={() => { void salvar(); }}>
            <Save size={14} strokeWidth={1.75} aria-hidden /> {salvando ? 'Salvando…' : 'Salvar vigência'}
          </button>
        </div>
      </div>
      {gerais.length > 0 && (
        <div className="twrap section-gap">
          <table className="t">
            <thead><tr><th>A partir de</th><th>Prazo</th><th>Calendário</th><th>Alterado</th><th /></tr></thead>
            <tbody>
              {gerais.map((p) => (
                <tr key={p.id}>
                  <td>{competenciaBr(p.competencia)}</td><td>{p.diaUtil}º dia útil do mês seguinte</td><td>{nomeCal(p.calendario)}</td>
                  <td className="hint">{dataBr(p.alteradoEm)} · {nomeUsuario(p.alteradoPor)}</td>
                  <td className="go-acoes">
                    <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => { void excluir(p); }} aria-label="Excluir">
                      <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- regra de uma conta ----
interface RegraContaProps {
  conta: ContaBalancete; empresa: string; empresaNome: string; competencia: string; regras: Regras;
  onSalvo: () => void; onFechar: () => void;
}

function RegraContaModal({ conta, empresa, empresaNome, competencia, regras, onSalvo, onFechar }: RegraContaProps) {
  const { contexto, nomeUsuario, nomeEmpresa } = useGestao();
  const { toast } = useToast();
  const [aPartir, setAPartir] = useState(competencia);
  const [prazo, setPrazo] = useState('');
  const [resp, setResp] = useState('');
  const [valePara, setValePara] = useState(empresa);
  const [salvando, setSalvando] = useState(false);
  const prazos = regras.prazos.filter((p) => p.conta === conta.conta).sort((a, b) => b.competencia.localeCompare(a.competencia));
  const resps = regras.responsaveis.filter((r) => r.conta === conta.conta).sort((a, b) => b.competencia.localeCompare(a.competencia));
  const nada = !prazo && !resp;

  const salvar = async () => {
    setSalvando(true);
    try {
      if (prazo) {
        await gestaoApi.gravarPrazoBalancete({ conta: conta.conta, competencia: aPartir, diaUtil: prazo === 'herdar' ? null : Number(prazo), calendario: '' });
      }
      if (resp) {
        await gestaoApi.gravarResponsavelBalancete({ empresa: valePara, conta: conta.conta, competencia: aPartir, responsavel: resp === 'herdar' ? '' : resp });
      }
      toast(`Regra de ${conta.conta} gravada a partir de ${competenciaBr(aPartir)}.`, 'ok');
      onSalvo();
      onFechar();
    } catch (e) {
      toast(mensagemErro(e), 'err');
      setSalvando(false);
    }
  };
  const excluir = async (tipo: 'prazo' | 'responsavel', r: PrazoBalancete | ResponsavelBalancete) => {
    if (!window.confirm(`Excluir esta regra (a partir de ${competenciaBr(r.competencia)})?`)) return;
    try {
      if (tipo === 'prazo') await gestaoApi.excluirPrazoBalancete(r.id); else await gestaoApi.excluirResponsavelBalancete(r.id);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <Modal aberto largo titulo={`${conta.conta} · ${conta.descricao}`}
      sub={conta.nivel < 5 ? 'Grupo: a regra vale para todas as contas de baixo que não tenham regra própria.' : 'Conta analítica.'}
      onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || nada || !/^\d{4}-\d{2}$/.test(aPartir)} onClick={() => { void salvar(); }}>
            <Save size={14} strokeWidth={1.75} aria-hidden /> {salvando ? 'Salvando…' : 'Salvar'}
          </button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field">
          <label htmlFor="go-rc-comp">Vale a partir de</label>
          <input id="go-rc-comp" className="input" type="month" value={aPartir} onChange={(e) => setAPartir(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="go-rc-prazo">Prazo</label>
          <select id="go-rc-prazo" className="select" value={prazo} onChange={(e) => setPrazo(e.target.value)}>
            <option value="">— não alterar —</option>
            <option value="herdar">Seguir a regra de cima</option>
            {DIAS.map((d) => <option key={d} value={d}>{d}º dia útil do mês seguinte</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="go-rc-resp">Responsável</label>
          <select id="go-rc-resp" className="select" value={resp} onChange={(e) => setResp(e.target.value)}>
            <option value="">— não alterar —</option>
            <option value="herdar">Seguir a regra de cima</option>
            {(contexto?.usuarios ?? []).map((u) => <option key={u.username} value={u.username}>{u.nome}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="go-rc-emp">Responsável vale para</label>
          <select id="go-rc-emp" className="select" value={valePara} onChange={(e) => setValePara(e.target.value)} disabled={!resp}>
            <option value={empresa}>Só {empresaNome}</option>
            <option value="">Todas as empresas</option>
          </select>
        </div>
      </div>
      <div className="hint section-gap">
        Os meses antes de {competenciaBr(aPartir)} não mudam. Para trocar o responsável só num mês, grave a troca nesse mês e a volta no seguinte.
      </div>
      {(prazos.length > 0 || resps.length > 0) && (
        <div className="twrap section-gap">
          <table className="t">
            <thead><tr><th>Regra desta linha</th><th>A partir de</th><th>Valor</th><th>Empresa</th><th>Alterado</th><th /></tr></thead>
            <tbody>
              {prazos.map((p) => (
                <tr key={`p${p.id}`}>
                  <td>Prazo</td><td>{competenciaBr(p.competencia)}</td><td>{p.diaUtil ? `${p.diaUtil}º dia útil` : 'segue a regra de cima'}</td><td className="hint">todas</td>
                  <td className="hint">{dataBr(p.alteradoEm)} · {nomeUsuario(p.alteradoPor)}</td>
                  <td className="go-acoes"><button type="button" className="btn small ghost" onClick={() => { void excluir('prazo', p); }} aria-label="Excluir"><Trash2 size={13} strokeWidth={1.75} aria-hidden /></button></td>
                </tr>
              ))}
              {resps.map((r) => (
                <tr key={`r${r.id}`}>
                  <td>Responsável</td><td>{competenciaBr(r.competencia)}</td><td>{r.responsavel ? nomeUsuario(r.responsavel) : 'segue a regra de cima'}</td>
                  <td>{r.empresa ? nomeEmpresa(r.empresa) : <span className="hint">todas</span>}</td>
                  <td className="hint">{dataBr(r.alteradoEm)} · {nomeUsuario(r.alteradoPor)}</td>
                  <td className="go-acoes"><button type="button" className="btn small ghost" onClick={() => { void excluir('responsavel', r); }} aria-label="Excluir"><Trash2 size={13} strokeWidth={1.75} aria-hidden /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Modal>
  );
}
