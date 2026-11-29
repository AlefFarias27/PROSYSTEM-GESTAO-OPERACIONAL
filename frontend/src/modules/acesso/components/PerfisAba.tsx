/**
 * Aba Perfis: perfis prontos de permissão (lista + editor com a matriz de telas). O perfil de
 * fábrica (Administrador) não se exclui e mantém a Central de Acesso.
 */
import { useState } from 'react';
import { Copy, Plus, Save, Trash2 } from 'lucide-react';

import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import { dataHora, resumo, type Perfil, type PerfilIn, type Tela } from '../core/tipos';
import { acessoApi, mensagemErro } from '../services/acessoApi';
import MatrizPermissoes from './MatrizPermissoes';

interface Props {
  telas: Tela[];
  perfis: Perfil[];
  onGravado: (p: Perfil[]) => void;
}

interface Form extends PerfilIn { id: number | null; sistema: boolean }

const vazio = (): Form => ({ id: null, sistema: false, nome: '', descricao: '', permissoes: {} });

export default function PerfisAba({ telas, perfis, onGravado }: Props) {
  const { toast } = useToast();
  const podeEditar = usePodeEditar();
  const [f, setF] = useState<Form>(vazio);
  const [salvando, setSalvando] = useState(false);
  const [excluir, setExcluir] = useState<Perfil | null>(null);

  const abrir = (p: Perfil) => setF({ id: p.id, sistema: p.sistema, nome: p.nome, descricao: p.descricao, permissoes: p.permissoes });

  const salvar = async () => {
    if (!f.nome.trim()) { toast('Dê um nome ao perfil.', 'err'); return; }
    setSalvando(true);
    try {
      const lista = await acessoApi.gravarPerfil({ nome: f.nome, descricao: f.descricao, permissoes: f.permissoes }, f.id ?? undefined);
      onGravado(lista);
      const gravado = lista.find((p) => p.nome.toLowerCase() === f.nome.trim().toLowerCase());
      if (gravado) abrir(gravado);
      toast('Perfil gravado. Vale na hora para todos os usuários dele.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  const confirmarExclusao = async () => {
    if (!excluir) return;
    try {
      onGravado(await acessoApi.excluirPerfil(excluir.id));
      if (f.id === excluir.id) setF(vazio());
      toast('Perfil excluído.', 'ok');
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
          <h2>Perfis</h2>
          <div className="sub">Conjuntos prontos de telas e níveis. Mudou o perfil, mudou para todos os usuários que o usam.</div>
        </div>
        {podeEditar && (
          <div className="tools">
            <button type="button" className="btn gold small" onClick={() => setF(vazio())}><Plus size={14} strokeWidth={1.75} aria-hidden /> Novo perfil</button>
          </div>
        )}
      </div>
      <div className="grid two ac-grade">
        <div className="card flat">
          <div className="ac-perfis">
            {perfis.map((p) => (
              <button key={p.id} type="button" className={`ac-perfil${f.id === p.id ? ' on' : ''}`} onClick={() => abrir(p)}>
                <div className="row spread">
                  <b>{p.nome}</b>
                  {p.sistema && <span className="tag">De fábrica</span>}
                </div>
                {p.descricao && <div className="hint">{p.descricao}</div>}
                <div className="hint">{resumo(p.permissoes)} · {p.usuarios} usuário(s) · alterado {dataHora(p.alteradoEm)}{p.alteradoPor ? ` por ${p.alteradoPor}` : ''}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="card flat">
          <h3 className="ac-titulo">{f.id ? `Perfil ${f.nome}` : 'Novo perfil'}</h3>
          <div className="fields ac-form">
            <div className="field">
              <label htmlFor="ac-pnome">Nome *</label>
              <input id="ac-pnome" className="input" value={f.nome} disabled={!podeEditar} onChange={(e) => setF({ ...f, nome: e.target.value })} />
            </div>
            <div className="field">
              <label htmlFor="ac-pdesc">Descrição</label>
              <input id="ac-pdesc" className="input" value={f.descricao} disabled={!podeEditar} onChange={(e) => setF({ ...f, descricao: e.target.value })} />
            </div>
          </div>
          {f.sistema && <div className="notice">Perfil de fábrica: mantém sempre a edição da Central de Acesso.</div>}
          <MatrizPermissoes telas={telas} valor={f.permissoes} travadas={f.sistema ? ['acesso'] : []}
            onChange={podeEditar ? (permissoes) => setF({ ...f, permissoes }) : undefined} />
          {podeEditar && (
            <div className="row end section-gap">
              {f.id && !f.sistema && (
                <button type="button" className="btn danger" onClick={() => setExcluir(perfis.find((p) => p.id === f.id) ?? null)}>
                  <Trash2 size={14} strokeWidth={1.75} aria-hidden /> Excluir
                </button>
              )}
              {f.id && (
                <button type="button" className="btn" onClick={() => setF({ ...f, id: null, sistema: false, nome: `${f.nome} (cópia)` })}>
                  <Copy size={14} strokeWidth={1.75} aria-hidden /> Duplicar
                </button>
              )}
              <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>
                <Save size={14} strokeWidth={1.75} aria-hidden /> Salvar perfil
              </button>
            </div>
          )}
        </div>
      </div>

      <Modal aberto={!!excluir} titulo="Excluir perfil?" sub={excluir?.nome ?? ''} onFechar={() => setExcluir(null)}
        rodape={(
          <>
            <button type="button" className="btn" onClick={() => setExcluir(null)}>Cancelar</button>
            <button type="button" className="btn danger" onClick={() => { void confirmarExclusao(); }}>Excluir</button>
          </>
        )}>
        <p>Só dá para excluir perfil que nenhum usuário usa.</p>
      </Modal>
    </>
  );
}
