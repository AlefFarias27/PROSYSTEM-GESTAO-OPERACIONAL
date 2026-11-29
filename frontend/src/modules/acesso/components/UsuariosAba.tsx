/**
 * Aba Usuários: lista (pedidos pendentes primeiro) e o formulário de acesso de um login —
 * por PERFIL (permissões do perfil, mostradas só para leitura) ou POR TELA (matriz própria).
 */
import { useMemo, useState } from 'react';
import { Plus, Save, Trash2 } from 'lucide-react';

import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import {
  ROTULO_SITUACAO, dataHora, resumo, type Modo, type Perfil, type Permissoes, type Tela, type Usuario, type UsuarioIn,
} from '../core/tipos';
import { acessoApi, mensagemErro } from '../services/acessoApi';
import MatrizPermissoes from './MatrizPermissoes';

interface Props {
  telas: Tela[];
  usuarios: Usuario[];
  perfis: Perfil[];
  onGravado: (u: Usuario[]) => void;
}

interface Form extends UsuarioIn { username: string; novo: boolean }

const vazio = (): Form => ({ username: '', novo: true, nome: '', email: '', situacao: 'ativo', modo: 'perfil', perfilId: null, permissoes: {} });

const deUsuario = (u: Usuario): Form => ({
  username: u.username, novo: false, nome: u.nome, email: u.email, situacao: u.situacao === 'inativo' ? 'inativo' : 'ativo',
  modo: u.modo, perfilId: u.perfilId, permissoes: u.permissoes,
});

export default function UsuariosAba({ telas, usuarios, perfis, onGravado }: Props) {
  const { toast } = useToast();
  const podeEditar = usePodeEditar();
  const [f, setF] = useState<Form>(vazio);
  const [busca, setBusca] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [excluir, setExcluir] = useState<string | null>(null);

  const q = busca.toLowerCase().trim();
  const lista = usuarios.filter((u) => !q || `${u.username} ${u.nome} ${u.email} ${u.perfil ?? ''}`.toLowerCase().includes(q));
  const perfilSel = useMemo(() => perfis.find((p) => p.id === f.perfilId) ?? null, [perfis, f.perfilId]);
  const set = <K extends keyof Form>(k: K, v: Form[K]) => setF({ ...f, [k]: v });

  const salvar = async () => {
    if (!f.username.trim()) { toast('Informe o login (o mesmo usado no SSO).', 'err'); return; }
    if (f.modo === 'perfil' && !f.perfilId) { toast('Escolha o perfil de acesso.', 'err'); return; }
    setSalvando(true);
    try {
      const { username, nome, email, situacao, modo, perfilId, permissoes } = f;
      const lista2 = await acessoApi.gravarUsuario(username, { nome, email, situacao, modo, perfilId, permissoes });
      onGravado(lista2);
      const gravado = lista2.find((u) => u.username === username.trim().toLowerCase());
      if (gravado) setF(deUsuario(gravado));
      toast('Acesso gravado.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  const confirmarExclusao = async () => {
    if (!excluir) return;
    try {
      onGravado(await acessoApi.excluirUsuario(excluir));
      if (f.username === excluir) setF(vazio());
      toast('Usuário removido da Central de Acesso.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setExcluir(null);
    }
  };

  return (
    <>
      <div className="card-h">
        <div>
          <h2>Usuários</h2>
          <div className="sub">
            Quem entra pelo SSO sem cadastro fica sem acesso e aparece aqui como <b>pedido pendente</b>. Administradores do portal
            sempre entram.
          </div>
        </div>
        {podeEditar && (
          <div className="tools">
            <button type="button" className="btn gold small" onClick={() => setF(vazio())}><Plus size={14} strokeWidth={1.75} aria-hidden /> Novo usuário</button>
          </div>
        )}
      </div>
      <div className="grid two ac-grade">
        <div className="card flat">
          <input className="input" type="search" placeholder="Buscar login, nome ou perfil…" value={busca}
            onChange={(e) => setBusca(e.target.value)} aria-label="Buscar usuário" style={{ marginBottom: 10 }} />
          <div className="twrap ac-lista">
            <table className="t">
              <thead><tr><th className="first">Usuário</th><th>Situação</th><th>Acesso</th><th>Último acesso</th></tr></thead>
              <tbody>
                {lista.map((u) => (
                  <tr key={u.username} className={`ac-linha${f.username === u.username && !f.novo ? ' on' : ''}`} onClick={() => setF(deUsuario(u))}>
                    <td className="first"><b>{u.nome || u.username}</b><div className="hint">{u.username}</div></td>
                    <td><span className={`tag ${u.situacao === 'ativo' ? 'ok' : u.situacao === 'pendente' ? 'warn' : 'err'}`}>{ROTULO_SITUACAO[u.situacao]}</span></td>
                    <td>{u.situacao === 'pendente' ? '—' : u.modo === 'perfil' ? (u.perfil ?? 'Sem perfil') : `Por tela · ${resumo(u.permissoes)}`}</td>
                    <td className="nowrap">{dataHora(u.ultimoAcesso)}</td>
                  </tr>
                ))}
                {!lista.length && <tr><td className="empty-cell" colSpan={4}>Nenhum usuário cadastrado.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card flat">
          <h3 className="ac-titulo">{f.novo ? 'Novo usuário' : `Acesso de ${f.nome || f.username}`}</h3>
          <div className="fields ac-form">
            <div className="field">
              <label htmlFor="ac-login">Login (SSO) *</label>
              <input id="ac-login" className="input" value={f.username} disabled={!f.novo || !podeEditar}
                placeholder="Ex.: alef.farias" onChange={(e) => set('username', e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="ac-nome">Nome</label>
              <input id="ac-nome" className="input" value={f.nome} disabled={!podeEditar} onChange={(e) => set('nome', e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="ac-email">E-mail</label>
              <input id="ac-email" className="input" type="email" value={f.email} disabled={!podeEditar} onChange={(e) => set('email', e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="ac-sit">Situação</label>
              <select id="ac-sit" className="select" value={f.situacao} disabled={!podeEditar}
                onChange={(e) => set('situacao', e.target.value as Form['situacao'])}>
                <option value="ativo">Ativo</option><option value="inativo">Inativo (sem acesso)</option>
              </select>
            </div>
            <div className="field ac-largo">
              <span className="label">Forma de acesso</span>
              <div className="seg" role="radiogroup" aria-label="Forma de acesso">
                {([['perfil', 'Por perfil'], ['tela', 'Por tela']] as [Modo, string][]).map(([m, r]) => (
                  <button key={m} type="button" role="radio" aria-checked={f.modo === m} className={f.modo === m ? 'on' : ''}
                    disabled={!podeEditar} onClick={() => set('modo', m)}>{r}</button>
                ))}
              </div>
            </div>
            {f.modo === 'perfil' && (
              <div className="field ac-largo">
                <label htmlFor="ac-perfil">Perfil *</label>
                <select id="ac-perfil" className="select" value={f.perfilId ?? ''} disabled={!podeEditar}
                  onChange={(e) => set('perfilId', e.target.value ? Number(e.target.value) : null)}>
                  <option value="">Escolha…</option>
                  {perfis.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
                </select>
                {perfilSel?.descricao && <div className="hint">{perfilSel.descricao}</div>}
              </div>
            )}
          </div>
          {f.modo === 'perfil'
            ? perfilSel && (
              <>
                <div className="ac-sub">Telas do perfil {perfilSel.nome} (altere na aba Perfis)</div>
                <MatrizPermissoes telas={telas} valor={perfilSel.permissoes} />
              </>
            )
            : (
              <>
                <div className="ac-sub">Permissões deste usuário</div>
                <MatrizPermissoes telas={telas} valor={f.permissoes}
                  onChange={podeEditar ? (p: Permissoes) => set('permissoes', p) : undefined} />
              </>
            )}
          {podeEditar && (
            <div className="row end section-gap">
              {!f.novo && (
                <button type="button" className="btn danger" onClick={() => setExcluir(f.username)}><Trash2 size={14} strokeWidth={1.75} aria-hidden /> Remover</button>
              )}
              <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>
                <Save size={14} strokeWidth={1.75} aria-hidden /> Salvar acesso
              </button>
            </div>
          )}
        </div>
      </div>

      <Modal aberto={!!excluir} titulo="Remover o usuário da Central de Acesso?" sub={excluir ?? ''} onFechar={() => setExcluir(null)}
        rodape={(
          <>
            <button type="button" className="btn" onClick={() => setExcluir(null)}>Cancelar</button>
            <button type="button" className="btn danger" onClick={() => { void confirmarExclusao(); }}>Remover</button>
          </>
        )}>
        <p>Sem cadastro a pessoa perde o acesso; se ela entrar de novo, volta como pedido pendente.</p>
      </Modal>
    </>
  );
}
