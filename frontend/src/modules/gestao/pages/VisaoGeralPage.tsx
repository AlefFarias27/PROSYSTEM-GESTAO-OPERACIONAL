/**
 * Visão geral da Gestão Operacional: filtro único de empresa e competência, compartilhado pelos Painéis de
 * Acompanhamento (Atividades/Ocorrências, Fechamento do balancete, Certificados digitais, Processos Tramita
 * e Intimações fiscais) — cada um com seu funil de etapas (marcos), lista por empresa/consolidado e popup de
 * detalhe no duplo clique. Certificados/Processos/Intimações ignoram a competência (prazo corrido, não
 * recorrência mensal). Tudo respeita a visão da pessoa (a API só devolve o que ela pode ver).
 */
import { useEffect, useState } from 'react';
import { MultiSelect } from '../../../components/ui';
import { useGestao } from '../GestaoContext';
import { Carregando } from '../components/Comuns';
import {
  PainelAtividades, PainelBalancete, PainelCertificados, PainelIntimacoes, PainelProcessos,
} from '../components/PainelAcompanhamento';
import { competenciaAnterior } from '../core/balancete';
import type { Ocorrencia } from '../core/tiposPlanejamento';
import { ocorrenciasApi } from '../services/catalogoApi';

type PainelChave = 'atividades' | 'balancete' | 'certificados' | 'processos' | 'intimacoes';
const PAINEIS: Record<PainelChave, string> = {
  atividades: 'Atividades e ocorrências', balancete: 'Fechamento do balancete', certificados: 'Certificados digitais',
  processos: 'Processos Tramita', intimacoes: 'Intimações fiscais',
};

export default function VisaoGeralPage() {
  return <div className="stack go"><Carregando><Painel /></Carregando></div>;
}

function Painel() {
  const { contexto, registros, escopo, nomeUsuario } = useGestao();
  const [empresas, setEmpresas] = useState<string[]>([]);
  const [responsaveis, setResponsaveis] = useState<string[]>([]);
  const [setores, setSetores] = useState<string[]>([]);
  const [paineis, setPaineis] = useState<PainelChave[]>([]);
  const [competencia, setCompetencia] = useState(competenciaAnterior);
  const [ocorrencias, setOcorrencias] = useState<Ocorrencia[] | null>(null);
  const mostra = (p: PainelChave) => !paineis.length || paineis.includes(p);
  // Gestor vê todo mundo; quem tem subordinado também, mas só enquanto olhar "todos" (senão o filtro não tem o
  // que filtrar — sozinho, é só ele mesmo).
  const verResponsavel = !!contexto && (contexto.gestor || contexto.subordinados.length > 0) && registros?.escopo === 'todos';
  // "Setor" funde com "Responsável": a lista de pessoas que vai para os painéis é a união dos dois filtros.
  const pessoasFiltro = [...new Set([
    ...responsaveis,
    ...(contexto?.setores ?? []).filter((s) => setores.includes(String(s.id))).flatMap((s) => s.membros),
  ])];

  useEffect(() => {
    let vivo = true;
    ocorrenciasApi.listar(escopo)
      .then((l) => { if (vivo) setOcorrencias(l); })
      .catch(() => { if (vivo) setOcorrencias(null); });
    return () => { vivo = false; };
  }, [escopo]);

  return (
    <>
      <div className="filters go-filtros filtros-tela">
        <div className="field">
          <label>Empresa</label>
          <MultiSelect itens={(contexto?.empresas ?? []).map((e) => e.chave)} selecionados={empresas} onChange={setEmpresas}
            nome={['empresa', 'empresas']} formatar={(c) => contexto?.empresas.find((e) => e.chave === c)?.nome ?? c}
            busca vazio="Sem empresas" />
        </div>
        <div className="field narrow">
          <label htmlFor="vg-mes">Competência (atividades e balancete)</label>
          <input id="vg-mes" className="input" type="month" value={competencia} onChange={(e) => setCompetencia(e.target.value)} />
        </div>
        <div className="field">
          <label>Painéis</label>
          <MultiSelect itens={Object.keys(PAINEIS) as PainelChave[]} selecionados={paineis} onChange={(v) => setPaineis(v as PainelChave[])}
            nome={['painel', 'painéis']} formatar={(p) => PAINEIS[p as PainelChave]} />
        </div>
        {verResponsavel && (
          <div className="field">
            <label>Responsável</label>
            <MultiSelect itens={(contexto?.usuarios ?? []).map((u) => u.username)} selecionados={responsaveis} onChange={setResponsaveis}
              nome={['responsável', 'responsáveis']} formatar={nomeUsuario} busca vazio="Sem usuários" />
          </div>
        )}
        {verResponsavel && !!contexto?.setores.length && (
          <div className="field">
            <label>Setor</label>
            <MultiSelect itens={contexto.setores.map((s) => String(s.id))} selecionados={setores} onChange={setSetores}
              nome={['setor', 'setores']} formatar={(id) => contexto.setores.find((s) => String(s.id) === id)?.nome ?? id} />
          </div>
        )}
        <div className="spacer" />
        {(empresas.length || paineis.length || responsaveis.length || setores.length) > 0 && (
          <button type="button" className="btn small ghost" onClick={() => { setEmpresas([]); setPaineis([]); setResponsaveis([]); setSetores([]); }}>
            Limpar filtros
          </button>
        )}
        <span className="hint">{registros?.escopo === 'todos' ? 'Todos os registros' : 'Só os registros em que você é o responsável'}</span>
      </div>

      {mostra('atividades') && <PainelAtividades ocorrencias={ocorrencias} empresas={empresas} competencia={competencia} responsaveis={pessoasFiltro} />}
      {mostra('balancete') && <PainelBalancete empresas={empresas} competencia={competencia} responsaveis={pessoasFiltro} />}
      {mostra('certificados') && <PainelCertificados empresas={empresas} responsaveis={pessoasFiltro} />}
      {mostra('processos') && <PainelProcessos empresas={empresas} responsaveis={pessoasFiltro} />}
      {mostra('intimacoes') && <PainelIntimacoes empresas={empresas} responsaveis={pessoasFiltro} />}
    </>
  );
}
