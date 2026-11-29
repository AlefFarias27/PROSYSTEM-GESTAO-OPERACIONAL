/**
 * Menu lateral do ProSystem — porte desacoplado.
 *
 * A MARCAÇÃO é idêntica à do sistema de origem (`referencia/Sidebar.original.tsx`):
 * `.side > .brand + .nav + .side-base + .side-user + .sidetoggle + .foot`, com
 * `span.ic` / `span.mlbl` / `span.nbadge` dentro de cada link. As classes são o
 * contrato com `estilos/casca.css` — renomear qualquer uma quebra o desenho.
 *
 * O que saiu: store global, sessão, resumo da base e as contagens de negócio. Tudo
 * isso entra por PROPRIEDADE, porque é a parte que muda de sistema para sistema. O
 * que ficou é o que precisa ficar igual: a estrutura, os estados e os atalhos.
 *
 * ÍCONES: Lucide, caixa fixa de 18px e traço 1.6. Glifo de texto (◧ ▦ △) tem peso,
 * tamanho óptico e baseline diferentes entre si, muda com a fonte instalada no
 * sistema e, por ter largura variável, desalinha os rótulos.
 */
import { useEffect, useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { ChevronDown, ChevronsLeft, ChevronsRight, LogOut, type LucideIcon } from 'lucide-react';

export interface FilhoMenu {
  /** Rota sem a barra inicial: `cadastros/grupos`. */
  id: string;
  rotulo: string;
}

export interface ItemMenu {
  /** Rota sem a barra inicial: `panorama`. */
  id: string;
  rotulo: string;
  Icone: LucideIcon;
  /** Rótulo da seção. Itens seguidos com o mesmo grupo ficam sob um cabeçalho só. */
  grupo: string;
  /** Descrição curta: entra no `title` do link, junto com o atalho Alt+N. */
  dica: string;
  /** Subnível. Só abre quando a seção está ativa — senão o menu vira índice. */
  filhos?: FilhoMenu[];
}

/**
 * Distintivo do item: o estado que vale ver sem entrar na tela.
 *
 * `aviso` (dourado) SÓ para o que exige ação de quem está olhando. Contagem
 * informativa fica `neutro`, senão o número mais chamativo do menu é justamente o
 * que não pede nada.
 */
export interface Distintivo {
  texto: string;
  tom: 'neutro' | 'aviso';
  dica: string;
}

/** Bloco de contexto acima da sessão: o que está no ar agora. */
export interface ContextoLateral {
  /** Rótulo da linha: «Base no ar», «Ambiente», «Última sincronização». */
  rotulo: string;
  valor: string;
  sub?: string;
  /** Falso pinta o ponto e o valor em dourado: é o estado que pede providência. */
  ok: boolean;
  /** Dica do valor (a origem completa, por exemplo). */
  dica?: string;
}

export interface UsuarioLateral {
  nome: string;
  /** Papel/perfil, em uma palavra ou duas: «Administrador», «Por setor». */
  papel: string;
  dicaPapel?: string;
}

export interface SidebarProps {
  itens: ItemMenu[];
  /** Linha sob a marca: «ProSystem · Despesas». */
  sistema: string;
  recolhida: boolean;
  onRecolher: () => void;
  distintivo?: (id: string) => Distintivo | null;
  contexto?: ContextoLateral | null;
  usuario?: UsuarioLateral | null;
  onSair?: () => void;
  /** Caminho dos três PNGs da marca. Troque só se não estiverem na raiz pública. */
  marca?: { logo: string; mark: string; motto: string };
}

const MARCA_PADRAO = { logo: '/brand-logo.png', mark: '/brand-mark.png', motto: '/brand-motto.png' };

/*
 * ALTERAÇÃO LOCAL (ProSystem · Contabilidade, out/2026; trazida para a Gestão Operacional) — fora do kit original:
 * seções do menu recolhíveis. O título do grupo vira botão; os grupos fechados ficam
 * guardados no localStorage (falha silenciosa, como prefs.ts). Com a barra recolhida
 * (só ícones) os grupos não se aplicam e tudo aparece, como no kit. Item com `filhos: []` fica
 * destacado nas sub-rotas sem desenhar a lista (subtelas em abas dentro da tela).
 */
const CHAVE_GRUPOS = 'casca_grupos_fechados';

function lerGruposFechados(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(CHAVE_GRUPOS) ?? '[]');
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : [];
  } catch {
    return [];
  }
}

/** Iniciais para o avatar: "Felipe Sampaio" → "FS". */
export function iniciais(nome: string): string {
  const partes = nome.trim().split(/\s+/).filter(Boolean);
  if (!partes.length) return '?';
  const ultima = partes.length > 1 ? partes[partes.length - 1][0] : '';
  return (partes[0][0] + ultima).toUpperCase();
}

export default function Sidebar({
  itens, sistema, recolhida, onRecolher, distintivo, contexto, usuario, onSair,
  marca = MARCA_PADRAO,
}: SidebarProps) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [fechados, setFechados] = useState<string[]>(lerGruposFechados);

  const alternarGrupo = (grupo: string) => {
    setFechados((atual) => {
      const novo = atual.includes(grupo) ? atual.filter((g) => g !== grupo) : [...atual, grupo];
      try { localStorage.setItem(CHAVE_GRUPOS, JSON.stringify(novo)); } catch { /* modo privativo */ }
      return novo;
    });
  };

  // Alt+número: navegação direta. Alt em vez de Ctrl porque Ctrl+número é do browser.
  // Numera os itens que ESTÃO no menu: para quem vê menos telas, Alt+4 é o 4º item do
  // menu dele, não o 4º da lista completa.
  useEffect(() => {
    const atalho = (e: KeyboardEvent) => {
      if (!e.altKey || e.ctrlKey || e.metaKey) return;
      const n = Number(e.key);
      if (!n || n < 1 || n > itens.length) return;
      e.preventDefault();
      navigate(`/${itens[n - 1].id}`);
    };
    window.addEventListener('keydown', atalho);
    return () => window.removeEventListener('keydown', atalho);
  }, [navigate, itens]);

  // Ctrl+B recolhe. É a convenção de editor (VS Code) e não colide com nada.
  useEffect(() => {
    const atalho = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        onRecolher();
      }
    };
    window.addEventListener('keydown', atalho);
    return () => window.removeEventListener('keydown', atalho);
  }, [onRecolher]);

  // Onde cada grupo começa, calculado antes de desenhar.
  const linhas = itens.map((t, i) => ({
    t,
    i,
    abreGrupo: i === 0 || itens[i - 1].grupo !== t.grupo,
  }));

  return (
    <aside className="side">
      <div className="brand">
        <div className="brow">
          <img className="blogo" alt="Grupo Projeart" src={marca.logo} />
          <img className="bmark" alt="Projeart" src={marca.mark} />
        </div>
        <div className="bsys">{sistema}</div>
      </div>

      <nav className="nav">
        {linhas.map(({ t, i, abreGrupo }) => {
          const dist = distintivo?.(t.id) ?? null;
          const ativo = pathname === `/${t.id}` || pathname.startsWith(`/${t.id}/`);
          const { Icone } = t;
          const fechado = !recolhida && fechados.includes(t.grupo);

          return (
            <div key={t.id}>
              {abreGrupo && !recolhida && (
                <button
                  type="button"
                  className={`grp grp-toggle${fechado ? ' fechado' : ''}`}
                  onClick={() => alternarGrupo(t.grupo)}
                  aria-expanded={!fechado}
                  title={`${fechado ? 'Expandir' : 'Recolher'} a seção ${t.grupo}`}
                >
                  <span className="grp-txt">{t.grupo}</span>
                  <ChevronDown className="grp-seta" size={12} strokeWidth={2} aria-hidden />
                </button>
              )}
              {abreGrupo && recolhida && <div className="grpsep" />}

              {!fechado && <NavLink
                to={`/${t.id}`}
                end={!t.filhos}
                className={({ isActive }) => (isActive ? 'on' : '')}
                title={`${t.rotulo} — ${t.dica} (Alt+${i + 1})`}
                // Recolhido, o rótulo vira o balão de hover (`.nav a::after`). Sem este
                // atributo o menu recolhido fica de ícones mudos.
                data-lbl={t.rotulo}
              >
                <span className="ic"><Icone size={18} strokeWidth={1.6} aria-hidden /></span>
                <span className="mlbl">{t.rotulo}</span>
                {dist && (
                  <span className={`nbadge ${dist.tom}`} title={dist.dica}>{dist.texto}</span>
                )}
              </NavLink>}

              {/* Subníveis: só na seção ativa e só com o menu aberto. */}
              {!!t.filhos?.length && ativo && !recolhida && !fechado && (
                <div className="subnav">
                  {t.filhos.map((f) => (
                    <NavLink
                      key={f.id}
                      to={`/${f.id}`}
                      end
                      className={({ isActive }) => (isActive ? 'on' : '')}
                    >
                      {f.rotulo}
                    </NavLink>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </nav>

      {contexto && (
        <div className="side-base">
          <div className="sb-l">
            <span className={`sb-dot${contexto.ok ? '' : ' vazia'}`} />
            {contexto.rotulo}
          </div>
          <div className={`sb-v${contexto.ok ? '' : ' vazia'}`} title={contexto.dica ?? ''}>
            {contexto.valor}
          </div>
          {contexto.sub && <div className="sb-s">{contexto.sub}</div>}
        </div>
      )}

      {usuario && (
        <div className="side-user">
          <span className="su-av" aria-hidden>{iniciais(usuario.nome)}</span>
          <span className="su-txt">
            <span className="su-n" title={usuario.nome}>{usuario.nome}</span>
            <span className="su-r" title={usuario.dicaPapel}>{usuario.papel}</span>
          </span>
          {onSair && (
            <button className="su-out" onClick={onSair} title="Encerrar a sessão">
              <LogOut size={14} strokeWidth={1.75} aria-hidden />
            </button>
          )}
        </div>
      )}

      {/* Recolher: linha ROTULADA de largura inteira, o último controle da barra — e não
          um ícone mudo na linha da marca. Um alvo largo com texto se acha; um glifo
          disputando espaço com o logotipo, não. */}
      <button
        className="sidetoggle"
        onClick={onRecolher}
        title={`${recolhida ? 'Expandir' : 'Recolher'} o menu (Ctrl+B)`}
        aria-label={recolhida ? 'Expandir a barra lateral' : 'Recolher a barra lateral'}
      >
        <span className="ic">
          {recolhida
            ? <ChevronsRight size={16} strokeWidth={1.75} aria-hidden />
            : <ChevronsLeft size={16} strokeWidth={1.75} aria-hidden />}
        </span>
        <span className="st-lbl">Recolher menu</span>
      </button>

      <div className="foot">
        <img className="bmotto" alt="" src={marca.motto} />
      </div>
    </aside>
  );
}
