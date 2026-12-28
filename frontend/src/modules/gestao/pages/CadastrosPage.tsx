/**
 * Utilitários › Gestão Operacional › Cadastros (gestor = quem edita esta tela na Central de Acesso):
 * empresas (do grupo Focco ou avulsas, com regime tributário), fechamento do balancete (prazo geral e, por
 * conta, prazo e responsável com vigência), certificados digitais, processos Tramita e intimações fiscais.
 *
 * Obrigações fiscais recorrentes migraram para o Planejamento de Atividades (Utilitários › Catálogo/Perfis
 * e a tela "Atividades e ocorrências") — não há mais cadastro novo por aqui, para não duplicar o fluxo.
 */
import { useMemo, useState } from 'react';
import { Pencil, Plus, Save, Search, Settings2 } from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import { Carregando, Prazo } from '../components/Comuns';
import EmpresaPlanejamentoModal from '../components/EmpresaPlanejamentoModal';
import FormularioModal, { type Alvo } from '../components/FormularioModal';
import RegrasBalancete from '../components/RegrasBalancete';
import { dataBr } from '../core/situacao';
import { REGIMES_TRIBUTARIOS, type EmpresaGestao, type EmpresaIn, type RegimeTributario } from '../core/tipos';
import { gestaoApi, mensagemErro } from '../services/gestaoApi';

type Aba = 'empresas' | 'balancete' | 'certificados' | 'processos' | 'intimacoes';
const ABAS: [Aba, string][] = [
  ['empresas', 'Empresas'], ['balancete', 'Fechamento do balancete'], ['certificados', 'Certificados digitais'],
  ['processos', 'Processos Tramita'], ['intimacoes', 'Intimações fiscais'],
];
const AJUDA: Record<Aba, string> = {
  empresas: 'As do grupo vêm do Focco (matriz e filiais pela raiz do CNPJ); nome/CNPJ delas não mudam aqui. '
    + 'Cadastre também empresas avulsas (fora do grupo) e o regime tributário de cada uma.',
  certificados: 'Identificação, tipo e validade de cada certificado, com o responsável que acompanha o vencimento.',
  balancete: 'Prazo para fechar o balancete (Nº dia útil do mês seguinte) e, por conta ou grupo do plano do Focco, prazo e responsável — tudo a partir de uma competência.',
  processos: 'Processos e protocolos no Tramita: número, assunto, próximo prazo, situação e responsável.',
  intimacoes: 'Intimações fiscais: órgão, número, assunto, ciência, prazo de resposta, situação e responsável.',
};

export default function CadastrosPage() {
  return <div className="stack go"><Carregando><Cadastros /></Carregando></div>;
}

function Cadastros() {
  const { contexto, registros, nomeUsuario, nomeEmpresa, recarregarContexto } = useGestao();
  const podeEditar = usePodeEditar();
  const [aba, setAba] = useState<Aba>('empresas');
  const [busca, setBusca] = useState('');
  const [alvo, setAlvo] = useState<Alvo | null>(null);
  const [empresaPlanejamento, setEmpresaPlanejamento] = useState<{ chave: string; nome: string } | null>(null);
  const [editandoEmpresa, setEditandoEmpresa] = useState<EmpresaGestao | 'novo' | null>(null);
  const termo = busca.trim().toLowerCase();
  const bate = (...partes: string[]) => !termo || partes.join(' ').toLowerCase().includes(termo);
  const r = registros;

  const usosEmpresa = useMemo(() => {
    const m = new Map<string, number>();
    if (r) [...r.certificados, ...r.atividades, ...r.processos, ...r.intimacoes].forEach((x) => m.set(x.empresa, (m.get(x.empresa) ?? 0) + 1));
    return m;
  }, [r]);

  const novo = (): Alvo | null => ({
    empresas: null, certificados: { tipo: 'certificado', item: null }, balancete: null,
    processos: { tipo: 'processo', item: null }, intimacoes: { tipo: 'intimacao', item: null },
  } as Record<Aba, Alvo | null>)[aba];

  const editar = (a: Alvo) => (
    <td className="go-acoes">
      <button type="button" className="btn small ghost" onClick={() => setAlvo(a)} disabled={!podeEditar}><Pencil size={13} strokeWidth={1.75} aria-hidden /> Editar</button>
    </td>
  );
  const contagem: Record<Aba, number | null> = {
    empresas: contexto?.empresas.length ?? 0, balancete: null, certificados: r?.certificados.length ?? 0,
    processos: r?.processos.length ?? 0, intimacoes: r?.intimacoes.length ?? 0,
  };

  let tabela;
  if (!r || !contexto) tabela = null;
  else if (aba === 'empresas') {
    tabela = (
      <table className="t">
        <thead><tr><th>Empresa</th><th>CNPJ</th><th>Origem</th><th>Regime tributário</th><th className="num">Registros</th><th /></tr></thead>
        <tbody>
          {contexto.empresas.filter((e) => bate(e.nome, e.cnpj)).map((e) => (
            <tr key={e.chave} className={e.ativo ? '' : 'muted'}>
              <td className="go-titulo">{e.nome}</td><td className="mono">{e.cnpj}</td>
              <td>{e.origem === 'focco' ? 'Grupo (Focco)' : e.origem === 'topmanager' ? 'Grupo (TopManager)' : 'Avulsa'}{!e.ativo && ' · inativa'}</td>
              <td>{e.regimeTributario ?? <span className="hint">sem regime</span>}</td>
              <td className="num">{usosEmpresa.get(e.chave) ?? 0}</td>
              <td className="go-acoes">
                <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoEmpresa(e)}>
                  <Pencil size={13} strokeWidth={1.75} aria-hidden /> Editar
                </button>
                <button type="button" className="btn small ghost" onClick={() => setEmpresaPlanejamento({ chave: e.chave, nome: e.nome })}>
                  <Settings2 size={13} strokeWidth={1.75} aria-hidden /> Perfis e exceções
                </button>
              </td>
            </tr>
          ))}
          {!contexto.empresas.length && <tr><td className="empty-cell" colSpan={6}>{contexto.aviso || 'Nenhuma empresa cadastrada.'}</td></tr>}
        </tbody>
      </table>
    );
  } else if (aba === 'certificados') {
    tabela = (
      <table className="t">
        <thead><tr><th>Identificação</th><th>Empresa</th><th>Tipo</th><th>Validade</th><th>Responsável</th><th>Alterado</th><th /></tr></thead>
        <tbody>
          {r.certificados.filter((c) => bate(c.nome, c.tipo, nomeEmpresa(c.empresa, c.empresaNome), nomeUsuario(c.responsavel))).map((c) => (
            <tr key={c.id}>
              <td className="go-titulo">{c.nome}</td><td className="go-emp">{nomeEmpresa(c.empresa, c.empresaNome)}</td><td>{c.tipo}</td><td><Prazo data={c.validade} /></td>
              <td>{nomeUsuario(c.responsavel)}</td><td className="hint">{dataBr(c.alteradoEm)} · {nomeUsuario(c.alteradoPor)}</td>
              {editar({ tipo: 'certificado', item: c })}
            </tr>
          ))}
          {!r.certificados.length && <tr><td className="empty-cell" colSpan={7}>Nenhum certificado cadastrado.</td></tr>}
        </tbody>
      </table>
    );
  } else if (aba === 'processos') {
    tabela = (
      <table className="t">
        <thead><tr><th>Processo / protocolo</th><th>Assunto</th><th>Empresa</th><th>Próximo prazo</th><th>Situação</th><th>Responsável</th><th /></tr></thead>
        <tbody>
          {r.processos.filter((p) => bate(p.numero, p.assunto, nomeEmpresa(p.empresa, p.empresaNome), nomeUsuario(p.responsavel))).map((p) => (
            <tr key={p.id}>
              <td className="mono">{p.numero}</td><td className="go-titulo">{p.assunto}</td><td className="go-emp">{nomeEmpresa(p.empresa, p.empresaNome)}</td>
              <td><Prazo data={p.prazo} /></td><td>{p.situacao}</td><td>{nomeUsuario(p.responsavel)}</td>
              {editar({ tipo: 'processo', item: p })}
            </tr>
          ))}
          {!r.processos.length && <tr><td className="empty-cell" colSpan={7}>Nenhum processo cadastrado.</td></tr>}
        </tbody>
      </table>
    );
  } else {
    tabela = (
      <table className="t">
        <thead><tr><th>Intimação</th><th>Órgão</th><th>Assunto</th><th>Empresa</th><th>Ciência</th><th>Prazo de resposta</th><th>Situação</th><th>Responsável</th><th /></tr></thead>
        <tbody>
          {r.intimacoes.filter((i) => bate(i.numero, i.orgao, i.assunto, nomeEmpresa(i.empresa, i.empresaNome), nomeUsuario(i.responsavel))).map((i) => (
            <tr key={i.id}>
              <td className="mono">{i.numero}</td><td>{i.orgao}</td><td className="go-titulo">{i.assunto}</td><td className="go-emp">{nomeEmpresa(i.empresa, i.empresaNome)}</td>
              <td>{dataBr(i.ciencia)}</td><td><Prazo data={i.prazo} /></td><td>{i.situacao}</td><td>{nomeUsuario(i.responsavel)}</td>
              {editar({ tipo: 'intimacao', item: i })}
            </tr>
          ))}
          {!r.intimacoes.length && <tr><td className="empty-cell" colSpan={9}>Nenhuma intimação cadastrada.</td></tr>}
        </tbody>
      </table>
    );
  }

  const alvoNovo = novo();
  return (
    <>
      {contexto && !contexto.gestor && (
        <div className="notice warn">Só quem pode <b>editar</b> esta tela na Central de Acesso cadastra e vê todos os registros; aqui aparecem só os seus.</div>
      )}
      <div className="card">
        <div className="tabs" role="tablist">
          {ABAS.map(([a, rot]) => (
            <button key={a} type="button" role="tab" aria-selected={aba === a} className={aba === a ? 'on' : ''} onClick={() => { setAba(a); setBusca(''); }}>
              {rot}{contagem[a] !== null && <span className="go-cnt">{contagem[a]}</span>}
            </button>
          ))}
        </div>
        <div className="row spread">
          <div className="hint go-ajuda">{AJUDA[aba]}</div>
          {aba !== 'balancete' && (
          <div className="row">
            <label className="go-busca-in">
              <Search size={14} strokeWidth={1.75} aria-hidden />
              <input className="input" type="search" placeholder="buscar" value={busca} onChange={(e) => setBusca(e.target.value)} aria-label="Buscar no cadastro" />
            </label>
            {alvoNovo && (
              <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setAlvo(alvoNovo)}>
                <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar
              </button>
            )}
            {aba === 'empresas' && (
              <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditandoEmpresa('novo')}>
                <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar empresa avulsa
              </button>
            )}
          </div>
          )}
        </div>
        {aba === 'balancete' ? <div className="section-gap"><RegrasBalancete /></div> : <div className="twrap tall section-gap">{tabela}</div>}
        <div className="foot-note">
          Responsáveis = usuários ativos da Central de Acesso. Quem edita esta tela é gestor: vê todos os registros, alterna «Todos / Meus»
          no topo e cadastra; os demais veem só os registros em que são o responsável.
        </div>
      </div>
      {alvo && <FormularioModal key={`${alvo.tipo}-${alvo.item?.id ?? 'novo'}`} alvo={alvo} onFechar={() => setAlvo(null)} />}
      {empresaPlanejamento && (
        <EmpresaPlanejamentoModal empresa={empresaPlanejamento.chave} empresaNome={empresaPlanejamento.nome}
          onFechar={() => setEmpresaPlanejamento(null)} />
      )}
      {editandoEmpresa && (
        <EditorEmpresa alvo={editandoEmpresa === 'novo' ? null : editandoEmpresa} onFechar={() => setEditandoEmpresa(null)}
          onSalvo={() => { setEditandoEmpresa(null); void recarregarContexto(); }} />
      )}
    </>
  );
}

function EditorEmpresa({ alvo, onFechar, onSalvo }: { alvo: EmpresaGestao | null; onFechar: () => void; onSalvo: () => void }) {
  const { toast } = useToast();
  const avulsa = !alvo || alvo.origem === 'avulsa';
  const [v, setV] = useState<EmpresaIn>(() => ({
    nome: alvo?.nome ?? '', cnpj: alvo?.cnpj ?? '', regimeTributario: alvo?.regimeTributario ?? null,
    ativo: alvo?.ativo ?? true, obs: alvo?.obs ?? '',
  }));
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await gestaoApi.gravarEmpresa(alvo?.id ?? null, v);
      onSalvo();
      toast('Empresa salva.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Empresa${alvo ? ` ${alvo.origem === 'focco' ? '(Focco)' : alvo.origem === 'topmanager' ? '(TopManager)' : '(avulsa)'}` : ' avulsa'}`}
      onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>
            <Save size={14} strokeWidth={1.75} aria-hidden /> {salvando ? 'Salvando…' : 'Salvar'}
          </button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo">
          <label htmlFor="emp-nome">Nome *</label>
          <input id="emp-nome" className="input" value={v.nome} maxLength={255} disabled={!avulsa}
            onChange={(e) => setV({ ...v, nome: e.target.value })} />
          {!avulsa && (
            <div className="hint">
              {alvo?.origem === 'topmanager' ? 'Empresa do grupo: nome vem do TopManager, não dá para editar aqui.'
                : 'Empresa do grupo: nome vem do Focco, não dá para editar aqui.'}
            </div>
          )}
        </div>
        <div className="field">
          <label htmlFor="emp-cnpj">CNPJ</label>
          <input id="emp-cnpj" className="input" value={v.cnpj} maxLength={18} disabled={!avulsa}
            onChange={(e) => setV({ ...v, cnpj: e.target.value })} />
        </div>
        <div className="field narrow">
          <label htmlFor="emp-regime">Regime tributário</label>
          <select id="emp-regime" className="select" value={v.regimeTributario ?? ''}
            onChange={(e) => setV({ ...v, regimeTributario: (e.target.value || null) as RegimeTributario | null })}>
            <option value="">(sem regime)</option>
            {REGIMES_TRIBUTARIOS.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        </div>
        <div className="field narrow">
          <label className="go-check"><input type="checkbox" checked={v.ativo} onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Ativa</label>
        </div>
        <div className="field go-largo">
          <label htmlFor="emp-obs">Observações</label>
          <textarea id="emp-obs" className="input" rows={2} maxLength={4000} value={v.obs} onChange={(e) => setV({ ...v, obs: e.target.value })} />
        </div>
      </div>
    </Modal>
  );
}
