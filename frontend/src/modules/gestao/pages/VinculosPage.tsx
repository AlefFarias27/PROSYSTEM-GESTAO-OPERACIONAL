/**
 * Utilitários › Gestão Operacional › Vínculo com o legado (Planejamento de Atividades, Fase 3): mapeamento
 * manual empresa+atividade → registro legado (nunca por descrição) e os vínculos já criados na liberação do
 * planejamento. Vínculo é sempre unidirecional (legado → novo) — aqui só se cadastra o DE-PARA e se reconcilia;
 * a sincronização em si acontece nos próprios módulos legados.
 */
import { useEffect, useState } from 'react';
import { Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import StatusOcorrenciaTag from '../components/StatusOcorrenciaTag';
import { ROTULO_MODULO_LEGADO, type AtivModelo, type MapeamentoLegado, type VinculoLegado } from '../core/tiposPlanejamento';
import { catalogoApi, mensagemErro, vinculosApi } from '../services/catalogoApi';
import { gestaoApi } from '../services/gestaoApi';

export default function VinculosPage() {
  const { contexto } = useGestao();
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const empresas = contexto?.empresas ?? [];
  const [empresa, setEmpresa] = useState(empresas[0]?.chave ?? '');
  const [modelos, setModelos] = useState<AtivModelo[]>([]);
  const [mapeamentos, setMapeamentos] = useState<MapeamentoLegado[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [criando, setCriando] = useState(false);

  const carregar = () => {
    if (!empresa) return;
    Promise.all([catalogoApi.modelos(), vinculosApi.mapeamentos(empresa)])
      .then(([m, mp]) => { setModelos(m); setMapeamentos(mp); setErro(null); })
      .catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(() => { carregar(); }, [empresa]); // eslint-disable-line react-hooks/exhaustive-deps

  const excluir = async (id: number) => {
    if (!window.confirm('Remover este mapeamento?')) return;
    try {
      await vinculosApi.excluirMapeamento(empresa, id);
      carregar();
      toast('Mapeamento removido.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const reconciliar = async () => {
    try {
      const r = await vinculosApi.reconciliar(empresa);
      toast(`Reconciliado: ${r.atualizados} de ${r.total} vínculo(s) atualizado(s).`, 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const atividadesVinculaveis = modelos.filter((m) => m.vinculoModuloLegado && m.ativo);

  return (
    <div className="stack go">
      <div className="card">
        <div className="row spread">
          <div className="field"><label htmlFor="vinc-empresa">Empresa</label>
            <select id="vinc-empresa" className="select" value={empresa} onChange={(e) => setEmpresa(e.target.value)}>
              {empresas.map((e) => <option key={e.chave} value={e.chave}>{e.nome}</option>)}
            </select></div>
          <button type="button" className="btn small ghost" onClick={() => { void reconciliar(); }}>
            <RefreshCw size={13} strokeWidth={1.75} aria-hidden /> Reconciliar agora
          </button>
        </div>
        {erro && <div className="notice err section-gap">{erro}</div>}

        <div className="row spread section-gap">
          <div className="hint">Mapeamento (empresa + atividade → registro legado)</div>
          <button type="button" className="btn small primary" disabled={!podeEditar || !atividadesVinculaveis.length} onClick={() => setCriando(true)}>
            <Plus size={13} strokeWidth={1.75} aria-hidden /> Novo mapeamento
          </button>
        </div>
        <div className="twrap section-gap">
          <table className="t">
            <thead><tr><th>Atividade</th><th>Módulo legado</th><th>Registro</th><th /></tr></thead>
            <tbody>
              {(mapeamentos ?? []).map((m) => (
                <tr key={m.id}>
                  <td className="go-titulo">{m.modeloNome}</td>
                  <td>{ROTULO_MODULO_LEGADO[m.moduloLegado]}</td>
                  <td>{m.registroLegadoRotulo}</td>
                  <td className="go-acoes">
                    <button type="button" className="btn small ghost" onClick={() => void excluir(m.id)}>
                      <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                    </button>
                  </td>
                </tr>
              ))}
              {mapeamentos && !mapeamentos.length && <tr><td className="empty-cell" colSpan={4}>Nenhum mapeamento para esta empresa.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      <VinculosCriados empresa={empresa} />

      {criando && (
        <NovoMapeamentoModal empresa={empresa} atividades={atividadesVinculaveis} onFechar={() => setCriando(false)}
          onSalvo={() => { setCriando(false); carregar(); toast('Mapeamento cadastrado.', 'ok'); }} />
      )}
    </div>
  );
}

function VinculosCriados({ empresa }: { empresa: string }) {
  const [vinculos, setVinculos] = useState<VinculoLegado[] | null>(null);
  useEffect(() => {
    if (!empresa) return;
    vinculosApi.vinculos(empresa).then(setVinculos).catch(() => setVinculos([]));
  }, [empresa]);

  return (
    <div className="card">
      <div className="hint">Vínculos já criados (na liberação do planejamento)</div>
      <div className="twrap section-gap">
        <table className="t">
          <thead><tr><th>Atividade</th><th>Competência</th><th>Módulo legado</th><th>Registro</th><th>Situação</th><th>Sincronizado em</th></tr></thead>
          <tbody>
            {(vinculos ?? []).map((v) => (
              <tr key={v.id}>
                <td className="go-titulo">{v.modeloNome}</td>
                <td>{v.competenciaReferencia}</td>
                <td>{ROTULO_MODULO_LEGADO[v.moduloLegado]}</td>
                <td>{v.registroLegadoId}</td>
                <td><StatusOcorrenciaTag s={v.situacaoOcorrencia} /></td>
                <td className="hint">{v.sincronizadoEm ?? 'ainda não sincronizado'}</td>
              </tr>
            ))}
            {vinculos && !vinculos.length && <tr><td className="empty-cell" colSpan={6}>Nenhum vínculo criado ainda para esta empresa.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function NovoMapeamentoModal({ empresa, atividades, onFechar, onSalvo }: {
  empresa: string; atividades: AtivModelo[]; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [modeloId, setModeloId] = useState(atividades[0]?.id ?? 0);
  const [registroId, setRegistroId] = useState('');
  const [opcoes, setOpcoes] = useState<{ valor: string; rotulo: string }[]>([]);
  const [salvando, setSalvando] = useState(false);
  const modelo = atividades.find((a) => a.id === modeloId);

  useEffect(() => {
    if (!modelo) return;
    const modulo = modelo.vinculoModuloLegado;
    if (modulo === 'balancete') {
      const hoje = new Date().toISOString().slice(0, 7);
      gestaoApi.balancete(empresa, hoje, 'todos')
        .then((b) => setOpcoes(b.contas.filter((c) => c.nivel === 5).map((c) => ({ valor: c.conta, rotulo: `${c.conta} — ${c.descricao}` }))))
        .catch(() => setOpcoes([]));
    } else {
      gestaoApi.registros('todos').then((r) => {
        const lista = modulo === 'certificado' ? r.certificados.filter((x) => x.empresa === empresa).map((x) => ({ valor: String(x.id), rotulo: x.nome }))
          : modulo === 'atividade_fiscal' ? r.atividades.filter((x) => x.empresa === empresa).map((x) => ({ valor: String(x.id), rotulo: x.descricao }))
          : modulo === 'processo_tramita' ? r.processos.filter((x) => x.empresa === empresa).map((x) => ({ valor: String(x.id), rotulo: `${x.numero} — ${x.assunto}` }))
          : r.intimacoes.filter((x) => x.empresa === empresa).map((x) => ({ valor: String(x.id), rotulo: `${x.numero} — ${x.assunto}` }));
        setOpcoes(lista);
      }).catch(() => setOpcoes([]));
    }
  }, [modelo, empresa]);

  const salvar = async () => {
    if (!modelo || !registroId) return;
    setSalvando(true);
    try {
      await vinculosApi.gravarMapeamento(empresa, { modeloId, moduloLegado: modelo.vinculoModuloLegado as never, registroLegadoId: registroId });
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) onFechar(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label="Novo mapeamento">
        <div className="modal-h"><h3>Novo mapeamento</h3></div>
        <div className="modal-b">
          <div className="fields go-form">
            <div className="field go-largo"><label htmlFor="map-modelo">Atividade *</label>
              <select id="map-modelo" className="select" value={modeloId}
                onChange={(e) => { setModeloId(Number(e.target.value)); setRegistroId(''); }}>
                {atividades.map((a) => <option key={a.id} value={a.id}>{a.nome} ({ROTULO_MODULO_LEGADO[a.vinculoModuloLegado as never]})</option>)}
              </select></div>
            <div className="field go-largo"><label htmlFor="map-registro">Registro legado correspondente *</label>
              <select id="map-registro" className="select" value={registroId} onChange={(e) => setRegistroId(e.target.value)}>
                <option value="">Selecione</option>
                {opcoes.map((o) => <option key={o.valor} value={o.valor}>{o.rotulo}</option>)}
              </select></div>
          </div>
        </div>
        <div className="modal-f">
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || !registroId} onClick={() => { void salvar(); }}>
            {salvando ? 'Salvando…' : 'Vincular'}
          </button>
        </div>
      </div>
    </div>
  );
}
