/**
 * Utilitários › Gestão Operacional › Cadastros (gestor = quem edita esta tela na Central de Acesso):
 * empresas (do Focco, só leitura), fechamento do balancete (prazo geral e, por
 * conta, prazo e responsável com vigência), obrigações fiscais, certificados digitais, atividades fiscais
 * recorrentes, processos Tramita e intimações fiscais.
 */
import { useMemo, useState } from 'react';
import { Pencil, Plus, Search } from 'lucide-react';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import { Carregando, Prazo } from '../components/Comuns';
import FormularioModal, { type Alvo } from '../components/FormularioModal';
import RegrasBalancete from '../components/RegrasBalancete';
import { dataBr } from '../core/situacao';

type Aba = 'empresas' | 'balancete' | 'obrigacoes' | 'certificados' | 'fiscais' | 'processos' | 'intimacoes';
const ABAS: [Aba, string][] = [
  ['empresas', 'Empresas'], ['balancete', 'Fechamento do balancete'], ['obrigacoes', 'Obrigações'], ['certificados', 'Certificados digitais'],
  ['fiscais', 'Atividades fiscais'], ['processos', 'Processos Tramita'], ['intimacoes', 'Intimações fiscais'],
];
const AJUDA: Record<Aba, string> = {
  empresas: 'As empresas vêm do Focco (matriz e filiais pela raiz do CNPJ), só leitura.',
  obrigacoes: 'Obrigações que as atividades fiscais usam. Obrigação com atividade não pode ser excluída.',
  certificados: 'Identificação, tipo e validade de cada certificado, com o responsável que acompanha o vencimento.',
  balancete: 'Prazo para fechar o balancete (Nº dia útil do mês seguinte) e, por conta ou grupo do plano do Focco, prazo e responsável — tudo a partir de uma competência.',
  fiscais: 'Atividade recorrente por empresa e obrigação do cadastro: descrição, responsável, periodicidade e primeiro vencimento.',
  processos: 'Processos e protocolos no Tramita: número, assunto, próximo prazo, situação e responsável.',
  intimacoes: 'Intimações fiscais: órgão, número, assunto, ciência, prazo de resposta, situação e responsável.',
};

export default function CadastrosPage() {
  return <div className="stack go"><Carregando><Cadastros /></Carregando></div>;
}

function Cadastros() {
  const { contexto, registros, nomeUsuario, nomeEmpresa } = useGestao();
  const podeEditar = usePodeEditar();
  const [aba, setAba] = useState<Aba>('empresas');
  const [busca, setBusca] = useState('');
  const [alvo, setAlvo] = useState<Alvo | null>(null);
  const termo = busca.trim().toLowerCase();
  const bate = (...partes: string[]) => !termo || partes.join(' ').toLowerCase().includes(termo);
  const r = registros;

  const usosEmpresa = useMemo(() => {
    const m = new Map<string, number>();
    if (r) [...r.certificados, ...r.atividades, ...r.processos, ...r.intimacoes].forEach((x) => m.set(x.empresa, (m.get(x.empresa) ?? 0) + 1));
    return m;
  }, [r]);

  const novo = (): Alvo | null => ({
    empresas: null, obrigacoes: { tipo: 'obrigacao', item: null }, certificados: { tipo: 'certificado', item: null },
    balancete: null, fiscais: { tipo: 'atividade', item: null },
    processos: { tipo: 'processo', item: null }, intimacoes: { tipo: 'intimacao', item: null },
  } as Record<Aba, Alvo | null>)[aba];

  const editar = (a: Alvo) => (
    <td className="go-acoes">
      <button type="button" className="btn small ghost" onClick={() => setAlvo(a)} disabled={!podeEditar}><Pencil size={13} strokeWidth={1.75} aria-hidden /> Editar</button>
    </td>
  );
  const contagem: Record<Aba, number | null> = {
    empresas: contexto?.empresas.length ?? 0, balancete: null, obrigacoes: r?.obrigacoes.length ?? 0, certificados: r?.certificados.length ?? 0,
    fiscais: r?.atividades.length ?? 0, processos: r?.processos.length ?? 0, intimacoes: r?.intimacoes.length ?? 0,
  };

  let tabela;
  if (!r || !contexto) tabela = null;
  else if (aba === 'empresas') {
    tabela = (
      <table className="t">
        <thead><tr><th>Empresa</th><th>CNPJ</th><th>Estabelecimentos no Focco</th><th className="num">Registros</th></tr></thead>
        <tbody>
          {contexto.empresas.filter((e) => bate(e.nome, e.cnpj)).map((e) => (
            <tr key={e.chave}>
              <td className="go-titulo">{e.nome}</td><td className="mono">{e.cnpj}</td><td>{e.empresas.join(', ')}</td>
              <td className="num">{usosEmpresa.get(e.chave) ?? 0}</td>
            </tr>
          ))}
          {!contexto.empresas.length && <tr><td className="empty-cell" colSpan={4}>{contexto.aviso || 'Nenhuma empresa no Focco.'}</td></tr>}
        </tbody>
      </table>
    );
  } else if (aba === 'obrigacoes') {
    tabela = (
      <table className="t">
        <thead><tr><th>Obrigação</th><th>Esfera</th><th className="num">Atividades fiscais</th><th /></tr></thead>
        <tbody>
          {r.obrigacoes.filter((o) => bate(o.nome, o.esfera)).map((o) => (
            <tr key={o.id}><td className="go-titulo">{o.nome}</td><td>{o.esfera}</td><td className="num">{o.atividades}</td>{editar({ tipo: 'obrigacao', item: o })}</tr>
          ))}
          {!r.obrigacoes.length && <tr><td className="empty-cell" colSpan={4}>Nenhuma obrigação cadastrada.</td></tr>}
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
  } else if (aba === 'fiscais') {
    const lista = r.atividades.filter((a) => bate(a.descricao, a.obrigacaoNome, nomeEmpresa(a.empresa, a.empresaNome), nomeUsuario(a.responsavel)));
    tabela = (
      <table className="t">
        <thead><tr><th>Atividade</th><th>Empresa</th><th>Obrigação</th><th>Responsável</th><th>Periodicidade</th><th>Primeiro vencimento</th><th>Próximo</th><th className="num">Conclusões</th><th /></tr></thead>
        <tbody>
          {lista.map((a) => (
            <tr key={a.id}>
              <td className="go-titulo">{a.descricao}</td><td className="go-emp">{nomeEmpresa(a.empresa, a.empresaNome)}</td>
              <td>{a.obrigacaoNome}</td>
              <td>{nomeUsuario(a.responsavel)}</td><td>{a.periodicidade}</td><td>{dataBr(a.primeiroVencimento)}</td><td><Prazo data={a.proximoVencimento} /></td>
              <td className="num">{a.conclusoes}</td>
              {editar({ tipo: 'atividade', item: a })}
            </tr>
          ))}
          {!lista.length && <tr><td className="empty-cell" colSpan={9}>Nenhuma atividade cadastrada.</td></tr>}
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
    </>
  );
}
