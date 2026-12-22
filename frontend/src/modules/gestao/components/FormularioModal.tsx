/**
 * Cadastro (gestor): obrigação, certificado digital, atividade fiscal, processo Tramita e intimação fiscal.
 * Empresa = lista do Focco; responsável = usuários ativos da Central de Acesso. (O lado contábil é o fechamento
 * do balancete, com regras próprias.)
 */
import { useState, type ReactNode } from 'react';
import { Save, Trash2 } from 'lucide-react';
import { ComboBox, Modal, useToast } from '../../../components/ui';
import { useGestao } from '../GestaoContext';
import { useListaCombo } from '../hooks/useListaCombo';
import {
  ESFERAS, PERIODICIDADES, SITUACOES_INTIMACAO, SITUACOES_PROCESSO, TIPOS_CERTIFICADO, type Atividade, type Certificado,
  type Esfera, type Intimacao, type Obrigacao, type Periodicidade, type Processo, type SituacaoIntimacao,
  type SituacaoProcesso, type TipoCertificado,
} from '../core/tipos';
import { gestaoApi, mensagemErro, type Cadastro } from '../services/gestaoApi';

export type Alvo =
  | { tipo: 'obrigacao'; item: Obrigacao | null }
  | { tipo: 'certificado'; item: Certificado | null }
  | { tipo: 'atividade'; item: Atividade | null }
  | { tipo: 'processo'; item: Processo | null }
  | { tipo: 'intimacao'; item: Intimacao | null };

const NOMES: Record<Alvo['tipo'], string> = {
  obrigacao: 'Obrigação fiscal', certificado: 'Certificado digital', atividade: 'Atividade fiscal', processo: 'Processo Tramita',
  intimacao: 'Intimação fiscal',
};
const ROTA: Record<Alvo['tipo'], Cadastro> = {
  obrigacao: 'obrigacoes', certificado: 'certificados', atividade: 'atividades', processo: 'processos', intimacao: 'intimacoes',
};

type Valores = Record<string, string>;

function inicial(a: Alvo): Valores {
  switch (a.tipo) {
    case 'obrigacao': return { nome: a.item?.nome ?? '', esfera: a.item?.esfera ?? 'Federal' };
    case 'certificado': return {
      empresa: a.item?.empresa ?? '', nome: a.item?.nome ?? '', tipo: a.item?.tipo ?? 'A1', validade: a.item?.validade ?? '',
      responsavel: a.item?.responsavel ?? '', obs: a.item?.obs ?? '',
    };
    case 'atividade': return {
      empresa: a.item?.empresa ?? '', descricao: a.item?.descricao ?? '',
      obrigacaoId: a.item?.obrigacaoId ? String(a.item.obrigacaoId) : '', responsavel: a.item?.responsavel ?? '',
      periodicidade: a.item?.periodicidade ?? 'Mensal', primeiroVencimento: a.item?.primeiroVencimento ?? '', obs: a.item?.obs ?? '',
    };
    case 'processo': return {
      empresa: a.item?.empresa ?? '', numero: a.item?.numero ?? '', assunto: a.item?.assunto ?? '', prazo: a.item?.prazo ?? '',
      situacao: a.item?.situacao ?? 'Em andamento', responsavel: a.item?.responsavel ?? '', obs: a.item?.obs ?? '',
    };
    default: return {
      empresa: a.item?.empresa ?? '', orgao: a.item?.orgao ?? '', numero: a.item?.numero ?? '', assunto: a.item?.assunto ?? '',
      ciencia: a.item?.ciencia ?? '', prazo: a.item?.prazo ?? '', situacao: a.item?.situacao ?? 'Em análise',
      responsavel: a.item?.responsavel ?? '', obs: a.item?.obs ?? '',
    };
  }
}

export default function FormularioModal({ alvo, onFechar }: { alvo: Alvo; onFechar: () => void }) {
  const { contexto, registros, recarregar } = useGestao();
  const { toast } = useToast();
  const [v, setV] = useState<Valores>(() => inicial(alvo));
  const [salvando, setSalvando] = useState(false);
  const item = alvo.item;
  const set = (campo: string, valor: string) => setV((x) => ({ ...x, [campo]: valor }));
  const orgaos = useListaCombo('orgao');

  const empresas = contexto?.empresas ?? [];
  const empresaGravada = item && 'empresa' in item && !empresas.some((e) => e.chave === item.empresa) ? item : null;

  const salvar = async () => {
    setSalvando(true);
    try {
      const id = item?.id ?? null;
      if (alvo.tipo === 'obrigacao') await gestaoApi.gravarObrigacao(id, { nome: v.nome, esfera: v.esfera as Esfera });
      else if (alvo.tipo === 'certificado') {
        await gestaoApi.gravarCertificado(id, { empresa: v.empresa, nome: v.nome, tipo: v.tipo as TipoCertificado, validade: v.validade, responsavel: v.responsavel, obs: v.obs });
      } else if (alvo.tipo === 'atividade') {
        await gestaoApi.gravarAtividade(id, {
          empresa: v.empresa, descricao: v.descricao, obrigacaoId: Number(v.obrigacaoId) || 0, responsavel: v.responsavel,
          periodicidade: v.periodicidade as Periodicidade, primeiroVencimento: v.primeiroVencimento, obs: v.obs,
        });
      } else if (alvo.tipo === 'processo') {
        await gestaoApi.gravarProcesso(id, { empresa: v.empresa, numero: v.numero, assunto: v.assunto, prazo: v.prazo, situacao: v.situacao as SituacaoProcesso, responsavel: v.responsavel, obs: v.obs });
      } else {
        await gestaoApi.gravarIntimacao(id, {
          empresa: v.empresa, orgao: v.orgao, numero: v.numero, assunto: v.assunto, ciencia: v.ciencia, prazo: v.prazo,
          situacao: v.situacao as SituacaoIntimacao, responsavel: v.responsavel, obs: v.obs,
        });
      }
      await recarregar();
      toast(`${NOMES[alvo.tipo]} ${id ? 'alterado(a)' : 'cadastrado(a)'}.`, 'ok');
      onFechar();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  const excluir = async () => {
    if (!item) return;
    const extra = alvo.tipo === 'atividade' && alvo.item?.conclusoes ? ` O histórico de ${alvo.item.conclusoes} conclusão(ões) sai junto.` : '';
    if (!window.confirm(`Excluir este registro?${extra}`)) return;
    setSalvando(true);
    try {
      await gestaoApi.excluir(ROTA[alvo.tipo], item.id);
      await recarregar();
      toast('Registro excluído.', 'ok');
      onFechar();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  const titulo = `${item ? 'Editar' : 'Cadastrar'} · ${NOMES[alvo.tipo]}`;
  const campo = (id: string, rotulo: string, el: ReactNode, cls = '') => (
    <div className={`field${cls ? ` ${cls}` : ''}`}><label htmlFor={`go-f-${id}`}>{rotulo}</label>{el}</div>
  );
  const texto = (id: string, rotulo: string, max = 200) => campo(id, rotulo,
    <input id={`go-f-${id}`} className="input" value={v[id]} maxLength={max} onChange={(e) => set(id, e.target.value)} />);
  const data = (id: string, rotulo: string) => campo(id, rotulo,
    <input id={`go-f-${id}`} className="input" type="date" value={v[id]} onChange={(e) => set(id, e.target.value)} />, 'narrow');
  const lista = (id: string, rotulo: string, opcoes: readonly string[]) => campo(id, rotulo,
    <select id={`go-f-${id}`} className="select" value={v[id]} onChange={(e) => set(id, e.target.value)}>
      {opcoes.map((o) => <option key={o} value={o}>{o}</option>)}
    </select>);
  const empresa = () => campo('empresa', 'Empresa *',
    <select id="go-f-empresa" className="select" value={v.empresa} onChange={(e) => set('empresa', e.target.value)}>
      <option value="">Selecione</option>
      {empresaGravada && <option value={empresaGravada.empresa}>{empresaGravada.empresaNome || `Empresa ${empresaGravada.empresa}`}</option>}
      {empresas.map((e) => <option key={e.chave} value={e.chave}>{e.nome} · {e.cnpj}</option>)}
    </select>);
  const orgao = () => campo('orgao', 'Órgão * (ex.: SEFAZ, Receita Federal)',
    <ComboBox id="go-f-orgao" valor={v.orgao} onChange={(valor) => set('orgao', valor)}
      opcoes={orgaos.itens} onCriar={orgaos.criar} onInativar={orgaos.inativar} onReativar={orgaos.reativar} />);
  const responsavel = () => campo('responsavel', 'Responsável *',
    <select id="go-f-responsavel" className="select" value={v.responsavel} onChange={(e) => set('responsavel', e.target.value)}>
      <option value="">Selecione</option>
      {(contexto?.usuarios ?? []).map((u) => <option key={u.username} value={u.username}>{u.nome}</option>)}
    </select>);
  const obs = () => campo('obs', 'Observações',
    <textarea id="go-f-obs" className="input" rows={3} maxLength={4000} value={v.obs} onChange={(e) => set('obs', e.target.value)} />, 'go-largo');

  return (
    <Modal aberto largo titulo={titulo} onFechar={onFechar}
      sub={alvo.tipo === 'atividade' && alvo.item?.conclusoes
        ? `Já tem ${alvo.item.conclusoes} conclusão(ões): o próximo vencimento é o primeiro avançado por elas.` : undefined}
      rodape={(
        <>
          {item && <button type="button" className="btn danger" disabled={salvando} onClick={() => { void excluir(); }}><Trash2 size={14} strokeWidth={1.75} aria-hidden /> Excluir</button>}
          <span className="go-espaco" />
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>
            <Save size={14} strokeWidth={1.75} aria-hidden /> {salvando ? 'Salvando…' : 'Salvar'}
          </button>
        </>
      )}>
      <div className="fields go-form">
        {alvo.tipo === 'obrigacao' && (
          <>
            {texto('nome', 'Nome da obrigação *')}
            {lista('esfera', 'Esfera *', ESFERAS)}
          </>
        )}
        {alvo.tipo === 'certificado' && (
          <>
            {empresa()}
            {texto('nome', 'Identificação * (ex.: e-CNPJ Matriz)')}
            {lista('tipo', 'Tipo *', TIPOS_CERTIFICADO)}
            {data('validade', 'Validade *')}
            {responsavel()}
            {obs()}
          </>
        )}
        {alvo.tipo === 'atividade' && (
          <>
            {empresa()}
            {campo('descricao', 'Descrição da atividade *',
              <input id="go-f-descricao" className="input" value={v.descricao} maxLength={2000} onChange={(e) => set('descricao', e.target.value)} />, 'go-largo')}
            {campo('obrigacaoId', 'Obrigação *', (
              <select id="go-f-obrigacaoId" className="select" value={v.obrigacaoId} onChange={(e) => set('obrigacaoId', e.target.value)}>
                <option value="">Selecione</option>
                {(registros?.obrigacoes ?? []).map((o) => <option key={o.id} value={o.id}>{o.nome} · {o.esfera}</option>)}
              </select>
            ))}
            {responsavel()}
            {lista('periodicidade', 'Periodicidade *', PERIODICIDADES)}
            {data('primeiroVencimento', 'Primeiro vencimento *')}
            {obs()}
          </>
        )}
        {alvo.tipo === 'processo' && (
          <>
            {empresa()}
            {texto('numero', 'Número do processo / protocolo *', 80)}
            {campo('assunto', 'Assunto *', <input id="go-f-assunto" className="input" value={v.assunto} maxLength={2000} onChange={(e) => set('assunto', e.target.value)} />, 'go-largo')}
            {data('prazo', 'Próximo prazo')}
            {lista('situacao', 'Situação *', SITUACOES_PROCESSO)}
            {responsavel()}
            {obs()}
          </>
        )}
        {alvo.tipo === 'intimacao' && (
          <>
            {empresa()}
            {orgao()}
            {texto('numero', 'Número da intimação *', 80)}
            {campo('assunto', 'Assunto *', <input id="go-f-assunto" className="input" value={v.assunto} maxLength={2000} onChange={(e) => set('assunto', e.target.value)} />, 'go-largo')}
            {data('ciencia', 'Data da ciência *')}
            {data('prazo', 'Prazo de resposta *')}
            {lista('situacao', 'Situação *', SITUACOES_INTIMACAO)}
            {responsavel()}
            {obs()}
          </>
        )}
      </div>
    </Modal>
  );
}
