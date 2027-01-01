/**
 * Utilitários › Gestão Operacional › Setores: organograma — hierarquia de pessoas por setor, com cargo,
 * superior e vigência por vínculo. Uma pessoa pode ter mais de um vínculo ativo ao mesmo tempo (exceção de
 * subordinação múltipla): basta cadastrar um segundo vínculo dela com outro superior. Essa hierarquia passa a
 * cascatear visibilidade — quem está acima enxerga os registros de quem está abaixo (ver `docs/gestao-api.md`).
 */
import { useEffect, useState } from 'react';
import { Pencil, Plus, Trash2, Users } from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { mesParaVigenciaFim, mesParaVigenciaInicio, vigenciaParaMes } from '../core/tiposPlanejamento';
import type { Setor, SetorIn, SetorMembro, SetorMembroIn } from '../core/tiposSetor';
import { useGestao } from '../GestaoContext';
import { setorApi } from '../services/setorApi';
import { mensagemErro } from '../services/gestaoApi';

export default function SetoresPage() {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const { nomeUsuario } = useGestao();
  const [setores, setSetores] = useState<Setor[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [editando, setEditando] = useState<Setor | 'novo' | null>(null);
  const [membrosDe, setMembrosDe] = useState<Setor | null>(null);

  const carregar = () => {
    setorApi.setores().then((s) => { setSetores(s); setErro(null); }).catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(carregar, []);

  const excluir = async (s: Setor) => {
    if (!window.confirm(`Excluir o setor «${s.nome}» e todos os seus vínculos?`)) return;
    try {
      await setorApi.excluirSetor(s.id);
      carregar();
      toast('Setor excluído.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <div className="stack go">
      <div className="card">
        <div className="row spread">
          <div className="hint go-ajuda">
            Hierarquia de pessoas por setor (ex.: Contábil, Fiscal). Quem está acima de alguém na hierarquia
            passa a enxergar também os registros dessa pessoa. Uma pessoa pode ter mais de um superior ao
            mesmo tempo — cadastre um segundo vínculo dela para isso.
          </div>
          <button type="button" className="btn primary small" disabled={!podeEditar} onClick={() => setEditando('novo')}>
            <Plus size={14} strokeWidth={1.75} aria-hidden /> Cadastrar setor
          </button>
        </div>
        {erro && <div className="notice err section-gap">{erro}</div>}
        <div className="twrap tall section-gap">
          <table className="t">
            <thead><tr><th>Nome</th><th>Situação</th><th>Vínculos</th><th /></tr></thead>
            <tbody>
              {(setores ?? []).map((s) => (
                <tr key={s.id} className={s.ativo ? '' : 'muted'}>
                  <td className="go-titulo">{s.nome}</td>
                  <td>{s.ativo ? 'Ativo' : 'Inativo'}</td>
                  <td>{s.membros.length}</td>
                  <td className="go-acoes">
                    <button type="button" className="btn small ghost" onClick={() => setMembrosDe(s)}>
                      <Users size={13} strokeWidth={1.75} aria-hidden /> Vínculos
                    </button>
                    <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditando(s)}>
                      <Pencil size={13} strokeWidth={1.75} aria-hidden /> Editar
                    </button>
                    <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void excluir(s)}>
                      <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                    </button>
                  </td>
                </tr>
              ))}
              {setores && !setores.length && <tr><td className="empty-cell" colSpan={4}>Nenhum setor cadastrado.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
      {editando && (
        <EditorSetor alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); toast('Setor salvo.', 'ok'); }} />
      )}
      {membrosDe && (
        <MembrosDoSetor setor={membrosDe} nomeUsuario={nomeUsuario} onFechar={() => { setMembrosDe(null); carregar(); }} />
      )}
    </div>
  );
}

function EditorSetor({ alvo, onFechar, onSalvo }: { alvo: Setor | null; onFechar: () => void; onSalvo: () => void }) {
  const { toast } = useToast();
  const [v, setV] = useState<SetorIn>({ nome: alvo?.nome ?? '', ativo: alvo?.ativo ?? true });
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await setorApi.gravarSetor(alvo?.id ?? null, v);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Cadastrar'} · Setor`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="setor-nome">Nome *</label>
          <input id="setor-nome" className="input" value={v.nome} maxLength={160} onChange={(e) => setV({ ...v, nome: e.target.value })} /></div>
        <div className="field narrow"><label className="go-check">
          <input type="checkbox" checked={v.ativo} onChange={(e) => setV({ ...v, ativo: e.target.checked })} /> Ativo
        </label></div>
      </div>
    </Modal>
  );
}

function MembrosDoSetor({ setor, nomeUsuario, onFechar }: { setor: Setor; nomeUsuario: (u: string) => string; onFechar: () => void }) {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const [membros, setMembros] = useState<SetorMembro[]>(setor.membros);
  const [erro, setErro] = useState<string | null>(null);
  const [editando, setEditando] = useState<SetorMembro | 'novo' | null>(null);

  const carregar = () => {
    setorApi.setores().then((s) => { setMembros(s.find((x) => x.id === setor.id)?.membros ?? []); setErro(null); })
      .catch((e) => setErro(mensagemErro(e)));
  };

  const excluir = async (m: SetorMembro) => {
    if (!window.confirm(`Remover o vínculo de ${nomeUsuario(m.usuario)}?`)) return;
    try {
      await setorApi.excluirMembro(m.id);
      carregar();
      toast('Vínculo removido.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  return (
    <Modal aberto largo titulo={`Vínculos · ${setor.nome}`} onFechar={onFechar}
      sub="Cada linha vale a partir da vigência — trocar de cargo ou de superior não edita a linha antiga, cria uma nova."
      rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      {erro && <div className="notice err">{erro}</div>}
      <div className="row spread">
        <div />
        <button type="button" className="btn small primary" disabled={!podeEditar} onClick={() => setEditando('novo')}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Adicionar vínculo
        </button>
      </div>
      <div className="twrap tall section-gap">
        <table className="t">
          <thead><tr><th>Pessoa</th><th>Cargo</th><th>Superior</th><th>Vigência</th><th /></tr></thead>
          <tbody>
            {membros.map((m) => (
              <tr key={m.id}>
                <td className="go-titulo">{nomeUsuario(m.usuario)}</td>
                <td>{m.cargo || <span className="hint">—</span>}</td>
                <td>{m.superior ? nomeUsuario(m.superior) : <span className="hint">(topo da hierarquia)</span>}</td>
                <td>{m.vigenciaInicio || m.vigenciaFim ? `${m.vigenciaInicio || '—'} até ${m.vigenciaFim || '—'}` : 'sempre'}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditando(m)}>
                    <Pencil size={13} strokeWidth={1.75} aria-hidden /></button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void excluir(m)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden /></button>
                </td>
              </tr>
            ))}
            {!membros.length && <tr><td className="empty-cell" colSpan={5}>Nenhum vínculo cadastrado neste setor.</td></tr>}
          </tbody>
        </table>
      </div>
      {editando && (
        <EditorMembro setorId={setor.id} alvo={editando === 'novo' ? null : editando} onFechar={() => setEditando(null)}
          onSalvo={() => { setEditando(null); carregar(); }} />
      )}
    </Modal>
  );
}

function EditorMembro({ setorId, alvo, onFechar, onSalvo }: {
  setorId: number; alvo: SetorMembro | null; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const { contexto, nomeUsuario } = useGestao();
  const usuarios = contexto?.usuarios ?? [];
  const [usuario, setUsuario] = useState(alvo?.usuario ?? usuarios[0]?.username ?? '');
  const [cargo, setCargo] = useState(alvo?.cargo ?? '');
  const [superior, setSuperior] = useState(alvo?.superior ?? '');
  const [mesInicio, setMesInicio] = useState(alvo ? vigenciaParaMes(alvo.vigenciaInicio) : '');
  const [mesFim, setMesFim] = useState(alvo ? vigenciaParaMes(alvo.vigenciaFim) : '');
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      const body: SetorMembroIn = {
        setorId, usuario, cargo, superior,
        vigenciaInicio: mesParaVigenciaInicio(mesInicio), vigenciaFim: mesParaVigenciaFim(mesFim),
      };
      await setorApi.gravarMembro(body);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Adicionar'} · Vínculo`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || !usuario} onClick={() => { void salvar(); }}>
            {salvando ? 'Salvando…' : 'Salvar'}
          </button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field"><label htmlFor="memb-usuario">Pessoa *</label>
          <select id="memb-usuario" className="select" value={usuario} onChange={(e) => setUsuario(e.target.value)}>
            {usuarios.map((u) => <option key={u.username} value={u.username}>{nomeUsuario(u.username)}</option>)}
          </select></div>
        <div className="field"><label htmlFor="memb-cargo">Cargo</label>
          <input id="memb-cargo" className="input" value={cargo} maxLength={120} onChange={(e) => setCargo(e.target.value)} /></div>
        <div className="field"><label htmlFor="memb-superior">Superior</label>
          <select id="memb-superior" className="select" value={superior} onChange={(e) => setSuperior(e.target.value)}>
            <option value="">(topo da hierarquia)</option>
            {usuarios.filter((u) => u.username !== usuario).map((u) => <option key={u.username} value={u.username}>{nomeUsuario(u.username)}</option>)}
          </select>
          <div className="hint">Cadastrar um segundo vínculo desta pessoa com outro superior cria uma exceção —
            os dois passam a enxergar os registros dela.</div>
        </div>
        <div className="field narrow"><label htmlFor="memb-ini">Vigente a partir de</label>
          <input id="memb-ini" className="input" type="month" value={mesInicio} onChange={(e) => setMesInicio(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="memb-fim">Até (opcional)</label>
          <input id="memb-fim" className="input" type="month" value={mesFim} onChange={(e) => setMesFim(e.target.value)} /></div>
      </div>
    </Modal>
  );
}
