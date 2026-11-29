/**
 * Central de Acesso: abas Usuários e Perfis. Lê telas, usuários e perfis uma vez; cada
 * gravação devolve a lista atualizada. Alterar o próprio acesso relê as permissões da sessão.
 */
import { useCallback, useEffect, useState } from 'react';

import { useAcesso } from '../../../context/AcessoContext';
import PerfisAba from '../components/PerfisAba';
import UsuariosAba from '../components/UsuariosAba';
import type { Perfil, Tela, Usuario } from '../core/tipos';
import { acessoApi, mensagemErro } from '../services/acessoApi';

type Aba = 'usuarios' | 'perfis';

export default function AcessoPage() {
  const { recarregar } = useAcesso();
  const [aba, setAba] = useState<Aba>('usuarios');
  const [telas, setTelas] = useState<Tela[]>([]);
  const [usuarios, setUsuarios] = useState<Usuario[] | null>(null);
  const [perfis, setPerfis] = useState<Perfil[]>([]);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    let vivo = true;
    Promise.all([acessoApi.telas(), acessoApi.usuarios(), acessoApi.perfis()])
      .then(([t, u, p]) => { if (vivo) { setTelas(t); setUsuarios(u); setPerfis(p); } })
      .catch((e) => { if (vivo) setErro(mensagemErro(e)); });
    return () => { vivo = false; };
  }, []);

  const aoGravarUsuarios = useCallback((u: Usuario[]) => { setUsuarios(u); recarregar(); }, [recarregar]);
  const aoGravarPerfis = useCallback((p: Perfil[]) => {
    setPerfis(p);
    acessoApi.usuarios().then(setUsuarios).catch(() => { /* a lista de usuários atualiza na próxima leitura */ });
    recarregar();
  }, [recarregar]);

  const pendentes = usuarios?.filter((u) => u.situacao === 'pendente').length ?? 0;

  return (
    <div className="stack ac">
      {erro && <div className="notice err">{erro}</div>}
      <div className="card">
        <div className="tabs" role="tablist">
          <button type="button" role="tab" aria-selected={aba === 'usuarios'} className={aba === 'usuarios' ? 'on' : ''} onClick={() => setAba('usuarios')}>
            Usuários{pendentes ? ` · ${pendentes} pedido(s)` : ''}
          </button>
          <button type="button" role="tab" aria-selected={aba === 'perfis'} className={aba === 'perfis' ? 'on' : ''} onClick={() => setAba('perfis')}>
            Perfis
          </button>
        </div>
        {!usuarios && !erro && <div className="empty">Carregando…</div>}
        {usuarios && aba === 'usuarios' && <UsuariosAba telas={telas} usuarios={usuarios} perfis={perfis} onGravado={aoGravarUsuarios} />}
        {usuarios && aba === 'perfis' && <PerfisAba telas={telas} perfis={perfis} onGravado={aoGravarPerfis} />}
      </div>
    </div>
  );
}
