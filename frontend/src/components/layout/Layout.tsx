/**
 * A moldura do ProSystem · Gestão Operacional: a casca do kit envolvendo as telas. O que é DESTE sistema
 * mora aqui — itens do menu, títulos, o que vai no slot de ações e na faixa extra; o que é da casca
 * (medidas, cores, atalhos) fica em components/casca e NÃO se adapta.
 */
import { useMemo, type ReactNode } from 'react';
import { useLocation } from 'react-router-dom';
import { Casca } from '../casca';
import { ITENS, TITULOS, telaDaRota } from './menu';
import AbasUtilitario from './AbasUtilitario';
import FerramentasTela from './FerramentasTela';
import SemAcesso from './SemAcesso';
import { UTILITARIOS, utilitarioDaRota } from './utilitarios';
import { useAcesso } from '../../context/AcessoContext';
import { useAuth } from '../../context/AuthContext';
import { GestaoAcoes } from '../../modules/gestao';

/** Telas que gravam algo (as outras são só consulta e dispensam o aviso de visualização). */
const TELAS_COM_EDICAO = new Set([
  'gestao/certificados', 'gestao/contabeis', 'gestao/fiscais', 'gestao/tramita', 'gestao/intimacoes',
  'utilitarios/gestao/cadastros', 'utilitarios/gestao/calendario', 'acesso',
]);

export default function Layout({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const { usuario, logout } = useAuth();
  const { pode, carregando } = useAcesso();
  // Menu só com as telas que a pessoa pode ver (Central de Acesso); módulo dos utilitários, se vê ao menos uma aba.
  const itens = useMemo(() => ITENS.filter((i) => {
    const util = UTILITARIOS.find((u) => u.id === i.id);
    return util ? util.abas.some((a) => pode(a.tela)) : pode(i.id);
  }), [pode]);

  const rota = pathname.replace(/\/+$/, '') || '/gestao';
  // Utilitários: título = módulo; subtítulo = a aba (components/layout/utilitarios.ts).
  const util = utilitarioDaRota(rota);
  const [titulo, sub] = util
    ? [util.util.rotulo, util.aba ? `Utilitários · ${util.aba.rotulo} · ${util.aba.sub}` : 'Utilitários']
    : TITULOS[rota] ?? ['', ''];
  const tela = telaDaRota(rota);
  const bloqueada = !carregando && (rota === '/sem-acesso' || (tela !== null && !pode(tela)));
  // «Todos / Meus registros» nas telas da Gestão e nos Cadastros (no Calendário e na Central não se aplica).
  const comEscopo = rota === '/gestao' || rota.startsWith('/gestao/') || rota.startsWith('/utilitarios/gestao/cadastros');

  return (
    <Casca
      itens={itens}
      sistema="ProSystem · Gestão Operacional"
      titulo={bloqueada ? 'Acesso' : titulo}
      sub={bloqueada ? 'Central de Acesso' : sub}
      usuario={usuario ? { nome: usuario.nome, papel: usuario.role } : null}
      onSair={logout}
      // Sem paleta de comandos neste sistema: a busca não é desenhada (orientação do kit).
      onBuscar={undefined}
      acoes={bloqueada ? null : (
        <>
          {comEscopo && <GestaoAcoes />}
          {/* Ferramentas de todas as telas: esconder filtros e tela cheia. */}
          <FerramentasTela />
        </>
      )}
      barraExtra={bloqueada ? null : <AbasUtilitario />}
      prefsChave="prosystem_gestao_prefs"
    >
      {carregando ? null : bloqueada ? <SemAcesso /> : (
        <>
          {tela && TELAS_COM_EDICAO.has(tela) && !pode(tela, 'editar') && (
            <div className="notice">
              <b>Somente visualização.</b> Você pode consultar esta tela, mas não alterar: o que mudar aqui não é gravado.
              Para editar, peça a permissão na Central de Acesso.
            </div>
          )}
          {children}
        </>
      )}
    </Casca>
  );
}
