/**
 * Utilitários › Gestão Operacional › Perfis de empresa (Planejamento de Atividades, Fase 1): perfil reutilizável
 * (ex.: Simples Nacional – Comércio) com as atividades do catálogo aplicáveis, podendo sobrescrever periodicidade,
 * prazos, calendário, responsável/revisor e obrigatoriedade de revisão/evidência — campo não sobrescrito herda
 * do modelo. Uma empresa pode ter mais de um perfil (vínculo com vigência em Cadastros › Empresas, aqui só o
 * catálogo de perfis e o que cada um contém).
 */
import { useEffect, useState } from 'react';
import { Check, Pencil, Plus, Trash2, X } from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import EditorRegraVencimento from '../components/EditorRegraVencimento';
import { REGIMES_TRIBUTARIOS, type RegimeTributario } from '../core/tipos';
import {
  SOBRESCRITA_VAZIA, descreverRegra, type AtivModelo, type EmpresaPerfil, type Perfil, type PerfilAtividade,
  type PerfilAtividadeIn, type PerfilIn, type SobrescritaAtividade,
} from '../core/tiposPlanejamento';
import { catalogoApi, mensagemErro } from '../services/catalogoApi';

export default function PerfisPage() {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [perfis, setPerfis] = useState<Perfil[] | null>(null);
  const [pendencias, setPendencias] = useState<EmpresaPerfil[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [editando, setEditando] = useState<Perfil | 'novo' | null>(null);
  const [atividadesDe, setAtividadesDe] = useState<Perfil | null>(null);
  const [verPendencias, setVerPendencias] = useState(false);

  const carregar = () => {
    catalogoApi.perfis().then((p) => { setPerfis(p); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
    catalogoApi.perfisPendentes().then(setPendencias).catch(() => undefined);
  };
  useEffect(carregar, []);

  return (
    <div className="stack go">
      <div className="card">
        <div className="row spread">
          <div className="hint go-ajuda">
            Perfis reutilizáveis por várias empresas (ex.: Simples Nacional – Comércio, Lucro Real – Indústria). Cada
            perfil reúne atividades do catálogo, com a opção de sobrescrever periodicidade, prazos, responsável e revisão.
          </div>
          <div className="row">
            {pendencias.length > 0 && (
              <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setVerPendencias(true)}>
                <span className="tag warn">{pendencias.length}</span> pendência(s) de decisão
              </button>
            )}
            <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditando('novo')}>
              <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar perfil
            </button>
          </div>
        </div>
        {erro && <div className="notice err section-gap">{erro}</div>}
        <div className="twrap tall section-gap">
          <table className="t">
            <thead><tr><th>Código</th><th>Nome</th><th>Descrição</th><th>Situação</th><th>Regime tributário</th><th /></tr></thead>
            <tbody>
              {(perfis ?? []).map((p) => (
                <tr key={p.id} className={p.ativo ? '' : 'muted'}>
                  <td className="mono">{p.codigo}</td><td className="go-titulo">{p.nome}</td><td>{p.descricao}</td>
                  <td>{p.ativo ? 'Ativo' : 'Inativo'}</td>
                  <td>{p.regimeTributario ?? <span className="hint">—</span>}</td>
                  <td className="go-acoes">
                    <button type="button" className="btn small ghost" onClick={() => setAtividadesDe(p)}>Atividades</button>
                    <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditando(p)}>
                      <Pencil size={13} strokeWidth={1.75} aria-hidden /> Editar
                    </button>
                  </td>
                </tr>
              ))}
              {perfis && !perfis.length && <tr><td className="empty-cell" colSpan={6}>Nenhum perfil cadastrado.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
      {editando && (
        <EditorPerfil alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Perfil salvo.', 'ok'); }} />
      )}
      {atividadesDe && <AtividadesDoPerfil perfil={atividadesDe} onFechar={() => setAtividadesDe(null)} />}
      {verPendencias && (
        <PendenciasModal pendencias={pendencias} onFechar={() => setVerPendencias(false)}
          onDecidido={() => { carregar(); }} />
      )}
    </div>
  );
}

function PendenciasModal({ pendencias, onFechar, onDecidido }: {
  pendencias: EmpresaPerfil[]; onFechar: () => void; onDecidido: () => void;
}) {
  const { toast } = useToast();
  const [ocupado, setOcupado] = useState<number | null>(null);

  const decidir = async (p: EmpresaPerfil, status: 'vinculada' | 'nao_aplica') => {
    setOcupado(p.id);
    try {
      await catalogoApi.decidirPendencia(p.empresa, p.id, { status });
      onDecidido();
      toast(status === 'vinculada' ? 'Vínculo confirmado.' : 'Marcado como não se aplica.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setOcupado(null);
    }
  };

  return (
    <Modal aberto largo titulo="Pendências de decisão" onFechar={onFechar}
      sub="Vínculos sugeridos pela sincronização automática de regime tributário — ainda não valem até você confirmar."
      rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      <div className="twrap tall">
        <table className="t">
          <thead><tr><th>Empresa</th><th>Perfil sugerido</th><th /></tr></thead>
          <tbody>
            {pendencias.map((p) => (
              <tr key={p.id}>
                <td className="go-titulo">{p.empresaNome}</td>
                <td>{p.perfilNome}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small primary" disabled={ocupado === p.id} onClick={() => { void decidir(p, 'vinculada'); }}>
                    <Check size={13} strokeWidth={1.75} aria-hidden /> Confirmar vínculo
                  </button>
                  <button type="button" className="btn small ghost" disabled={ocupado === p.id} onClick={() => { void decidir(p, 'nao_aplica'); }}>
                    <X size={13} strokeWidth={1.75} aria-hidden /> Não se aplica
                  </button>
                </td>
              </tr>
            ))}
            {!pendencias.length && <tr><td className="empty-cell" colSpan={3}>Nenhuma pendência.</td></tr>}
          </tbody>
        </table>
      </div>
    </Modal>
  );
}

function EditorPerfil({ alvo, onFechar, onSalvo }: { alvo: Perfil | null; onFechar: () => void; onSalvo: () => void }) {
  const { toast } = useToast();
  const [v, setV] = useState<PerfilIn>(() => ({
    nome: alvo?.nome ?? '', descricao: alvo?.descricao ?? '', ativo: alvo?.ativo ?? true,
    regimeTributario: alvo?.regimeTributario ?? null,
  }));
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarPerfil(alvo?.id ?? null, v);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Perfil de empresa`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="perf-nome">Nome *</label>
          <input id="perf-nome" className="input" value={v.nome} maxLength={160} onChange={(e) => setV({ ...v, nome: e.target.value })} /></div>
        <div className="field go-largo"><label htmlFor="perf-desc">Descrição</label>
          <textarea id="perf-desc" className="input" rows={2} value={v.descricao} onChange={(e) => setV({ ...v, descricao: e.target.value })} /></div>
        <div className="field narrow"><label htmlFor="perf-regime">Regime tributário</label>
          <select id="perf-regime" className="select" value={v.regimeTributario ?? ''}
            onChange={(e) => setV({ ...v, regimeTributario: (e.target.value || null) as RegimeTributario | null })}>
            <option value="">(nenhum — perfil genérico)</option>
            {REGIMES_TRIBUTARIOS.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
          <div className="hint">Marca este perfil como o perfil oficial do regime: empresas com esse regime cadastrado
            (Cadastros › Empresas) são vinculadas a ele automaticamente.</div>
        </div>
        <div className="field narrow"><label className="go-check"><input type="checkbox" checked={v.ativo} onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Ativo</label></div>
      </div>
    </Modal>
  );
}

function AtividadesDoPerfil({ perfil, onFechar }: { perfil: Perfil; onFechar: () => void }) {
  const { toast } = useToast();
  const [vinculos, setVinculos] = useState<PerfilAtividade[] | null>(null);
  const [catalogo, setCatalogo] = useState<AtivModelo[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [editandoVinculo, setEditandoVinculo] = useState<PerfilAtividade | 'novo' | null>(null);

  const carregar = () => {
    Promise.all([catalogoApi.perfilAtividades(perfil.id), catalogoApi.modelos()])
      .then(([v, m]) => { setVinculos(v); setCatalogo(m); setErro(null); })
      .catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(() => { carregar(); }, [perfil.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const excluir = async (id: number) => {
    if (!window.confirm('Remover esta atividade do perfil?')) return;
    try {
      await catalogoApi.excluirPerfilAtividade(perfil.id, id);
      carregar();
      toast('Vínculo removido.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const naoVinculadas = catalogo.filter((m) => !(vinculos ?? []).some((v) => v.modeloId === m.id));

  return (
    <Modal aberto largo titulo={`Atividades do perfil · ${perfil.nome}`} onFechar={onFechar}
      rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      {erro && <div className="notice err">{erro}</div>}
      <div className="row spread">
        <div className="hint">Campo não sobrescrito aqui herda do catálogo.</div>
        <button type="button" className="btn small primary" disabled={!naoVinculadas.length} onClick={() => setEditandoVinculo('novo')}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Vincular atividade
        </button>
      </div>
      <div className="twrap tall section-gap">
        <table className="t">
          <thead><tr><th>Atividade</th><th>Aplicável</th><th>Periodicidade</th><th>Prazo interno</th><th>Prazo legal</th><th /></tr></thead>
          <tbody>
            {(vinculos ?? []).map((v) => (
              <tr key={v.id}>
                <td className="go-titulo">{v.modeloNome}</td>
                <td>{v.sobrescrita.aplicavel === null ? 'herda' : v.sobrescrita.aplicavel ? 'sim' : 'não'}</td>
                <td>{v.sobrescrita.periodicidade ?? 'herda'}</td>
                <td>{v.sobrescrita.regraInterna ? descreverRegra(v.sobrescrita.regraInterna) : 'herda'}</td>
                <td>{v.sobrescrita.regraLegal ? descreverRegra(v.sobrescrita.regraLegal) : 'herda'}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" onClick={() => setEditandoVinculo(v)}><Pencil size={13} strokeWidth={1.75} aria-hidden /></button>
                  <button type="button" className="btn small ghost" onClick={() => void excluir(v.id)}><Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                </td>
              </tr>
            ))}
            {vinculos && !vinculos.length && <tr><td className="empty-cell" colSpan={6}>Nenhuma atividade vinculada a este perfil.</td></tr>}
          </tbody>
        </table>
      </div>
      {editandoVinculo && (
        <EditorVinculo perfilId={perfil.id} alvo={editandoVinculo === 'novo' ? null : editandoVinculo}
          catalogo={editandoVinculo === 'novo' ? naoVinculadas : catalogo} onFechar={() => setEditandoVinculo(null)}
          onSalvo={() => { setEditandoVinculo(null); carregar(); }} />
      )}
    </Modal>
  );
}

function EditorVinculo({ perfilId, alvo, catalogo, onFechar, onSalvo }: {
  perfilId: number; alvo: PerfilAtividade | null; catalogo: AtivModelo[]; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [modeloId, setModeloId] = useState(alvo?.modeloId ?? catalogo[0]?.id ?? 0);
  const [s, setS] = useState<SobrescritaAtividade>(alvo?.sobrescrita ?? SOBRESCRITA_VAZIA);
  const [salvando, setSalvando] = useState(false);
  const campo = <K extends keyof SobrescritaAtividade>(k: K, v: SobrescritaAtividade[K]) => setS({ ...s, [k]: v });

  const salvar = async () => {
    setSalvando(true);
    try {
      const body: PerfilAtividadeIn = { ...s, modeloId };
      await catalogoApi.gravarPerfilAtividade(perfilId, body);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo="Vínculo perfil-atividade" onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="vinc-modelo">Atividade *</label>
          <select id="vinc-modelo" className="select" value={modeloId} disabled={!!alvo} onChange={(e) => setModeloId(Number(e.target.value))}>
            {catalogo.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
          </select></div>
        <div className="field narrow"><label htmlFor="vinc-aplicavel">Aplicável</label>
          <select id="vinc-aplicavel" className="select" value={s.aplicavel === null ? '' : String(s.aplicavel)}
            onChange={(e) => campo('aplicavel', e.target.value === '' ? null : e.target.value === 'true')}>
            <option value="">(herda do modelo)</option><option value="true">Sim</option><option value="false">Não</option>
          </select></div>

        <div className="go-largo go-regra-bloco">
          <div className="hint">Prazo interno — não sobrescrito aqui herda do modelo</div>
          <EditorRegraVencimento idPrefixo="vinc-int" valor={s.regraInterna} onChange={(r) => campo('regraInterna', r)} permiteHerdar />
        </div>
        <div className="go-largo go-regra-bloco">
          <div className="hint">Prazo legal — não sobrescrito aqui herda do modelo</div>
          <EditorRegraVencimento idPrefixo="vinc-leg" valor={s.regraLegal} onChange={(r) => campo('regraLegal', r)} permiteHerdar permiteNenhum />
        </div>

        <div className="field narrow"><label className="go-check">
          <input type="checkbox" checked={s.revisaoObrigatoria === true}
            onChange={(e) => campo('revisaoObrigatoria', e.target.checked ? true : null)} /> Exigir revisão (sobrescreve)
        </label></div>
        <div className="field narrow"><label className="go-check">
          <input type="checkbox" checked={s.evidenciaObrigatoria === true}
            onChange={(e) => campo('evidenciaObrigatoria', e.target.checked ? true : null)} /> Exigir evidência (sobrescreve)
        </label></div>

        {s.regraInterna === null && s.regraLegal === null && s.aplicavel === null && (
          <div className="hint go-largo">
            <X size={12} strokeWidth={1.75} aria-hidden /> Nenhum campo sobrescrito ainda — esta atividade seguirá
            integralmente a regra do catálogo para este perfil.
          </div>
        )}
      </div>
    </Modal>
  );
}
