/**
 * Perfis vinculados a uma empresa (com vigência) e exceções pontuais dela (Planejamento de Atividades, Fase 1).
 * Acessado a partir da aba Empresas de Cadastros — é aqui que uma atividade do catálogo passa a valer de fato
 * para uma empresa: catálogo → perfil (Utilitários › Perfis) → **esta tela** (perfil → empresa) → Planejamento
 * mensal (a prévia só considera o que estiver vinculado aqui).
 */
import { useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import EditorRegraVencimento from './EditorRegraVencimento';
import {
  SOBRESCRITA_VAZIA, descreverRegra, type AtivModelo, type EmpresaExcecao, type EmpresaExcecaoIn, type EmpresaPerfil,
  type Perfil, type SobrescritaAtividade,
} from '../core/tiposPlanejamento';
import { catalogoApi, mensagemErro } from '../services/catalogoApi';

interface Props {
  empresa: string;
  empresaNome: string;
  onFechar: () => void;
}

export default function EmpresaPlanejamentoModal({ empresa, empresaNome, onFechar }: Props) {
  const { toast } = useToast();
  const [perfis, setPerfis] = useState<Perfil[]>([]);
  const [vinculos, setVinculos] = useState<EmpresaPerfil[] | null>(null);
  const [excecoes, setExcecoes] = useState<EmpresaExcecao[] | null>(null);
  const [catalogo, setCatalogo] = useState<AtivModelo[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [vinculandoPerfil, setVinculandoPerfil] = useState(false);
  const [editandoExcecao, setEditandoExcecao] = useState<EmpresaExcecao | 'novo' | null>(null);

  const carregar = () => {
    Promise.all([catalogoApi.perfis(), catalogoApi.empresaPerfis(empresa), catalogoApi.empresaExcecoes(empresa), catalogoApi.modelos()])
      .then(([p, v, e, m]) => { setPerfis(p); setVinculos(v); setExcecoes(e); setCatalogo(m); setErro(null); })
      .catch((e) => setErro(mensagemErro(e)));
  };
  useEffect(() => { carregar(); }, [empresa]); // eslint-disable-line react-hooks/exhaustive-deps

  const removerPerfil = async (id: number) => {
    if (!window.confirm('Remover este perfil da empresa?')) return;
    try {
      await catalogoApi.excluirEmpresaPerfil(empresa, id);
      carregar();
      toast('Perfil removido da empresa.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const decidir = async (v: EmpresaPerfil, status: 'vinculada' | 'nao_aplica') => {
    try {
      await catalogoApi.decidirPendencia(empresa, v.id, { status });
      carregar();
      toast(status === 'vinculada' ? 'Vínculo confirmado.' : 'Marcado como não se aplica.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const removerExcecao = async (id: number) => {
    if (!window.confirm('Remover esta exceção?')) return;
    try {
      await catalogoApi.excluirEmpresaExcecao(empresa, id);
      carregar();
      toast('Exceção removida.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const perfisDisponiveis = perfis.filter((p) => p.ativo && !(vinculos ?? []).some((v) => v.perfilId === p.id));

  return (
    <Modal aberto largo titulo={`Perfis e exceções · ${empresaNome}`} onFechar={onFechar}
      sub="É aqui que uma atividade do catálogo passa a valer de fato para esta empresa."
      rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      {erro && <div className="notice err">{erro}</div>}

      <div className="row spread">
        <div className="hint">Perfis vinculados</div>
        <button type="button" className="btn small primary" disabled={!perfisDisponiveis.length} onClick={() => setVinculandoPerfil(true)}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Vincular perfil
        </button>
      </div>
      <div className="twrap section-gap">
        <table className="t">
          <thead><tr><th>Perfil</th><th>Vigência</th><th>Situação</th><th /></tr></thead>
          <tbody>
            {(vinculos ?? []).map((v) => (
              <tr key={v.id}>
                <td className="go-titulo">{v.perfilNome}</td>
                <td>{v.vigenciaInicio || v.vigenciaFim ? `${v.vigenciaInicio || '—'} até ${v.vigenciaFim || '—'}` : 'sempre'}</td>
                <td>
                  {v.status === 'pendente' && <span className="tag warn">sugerido — aguarda decisão</span>}
                  {v.status === 'vinculada' && <span className="tag ok">vinculado</span>}
                  {v.status === 'nao_aplica' && <span className="tag">não se aplica</span>}
                </td>
                <td className="go-acoes">
                  {v.status === 'pendente' && (
                    <>
                      <button type="button" className="btn small primary" onClick={() => void decidir(v, 'vinculada')}>Confirmar</button>
                      <button type="button" className="btn small ghost" onClick={() => void decidir(v, 'nao_aplica')}>Não se aplica</button>
                    </>
                  )}
                  <button type="button" className="btn small ghost" onClick={() => void removerPerfil(v.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
            {vinculos && !vinculos.length && <tr><td className="empty-cell" colSpan={4}>Nenhum perfil vinculado a esta empresa.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="row spread section-gap">
        <div className="hint">Exceções pontuais (prioridade sobre o perfil)</div>
        <button type="button" className="btn small primary" disabled={!catalogo.length} onClick={() => setEditandoExcecao('novo')}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Nova exceção
        </button>
      </div>
      <div className="twrap section-gap">
        <table className="t">
          <thead><tr><th>Atividade</th><th>Prazo interno</th><th>Prazo legal</th><th>Motivo</th><th /></tr></thead>
          <tbody>
            {(excecoes ?? []).map((e) => (
              <tr key={e.id}>
                <td className="go-titulo">{e.modeloNome}</td>
                <td>{e.sobrescrita.regraInterna ? descreverRegra(e.sobrescrita.regraInterna) : 'herda do perfil'}</td>
                <td>{e.sobrescrita.regraLegal ? descreverRegra(e.sobrescrita.regraLegal) : 'herda do perfil'}</td>
                <td className="hint">{e.motivo}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" onClick={() => setEditandoExcecao(e)}>Editar</button>
                  <button type="button" className="btn small ghost" onClick={() => void removerExcecao(e.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
            {excecoes && !excecoes.length && <tr><td className="empty-cell" colSpan={5}>Nenhuma exceção para esta empresa.</td></tr>}
          </tbody>
        </table>
      </div>

      {vinculandoPerfil && (
        <VincularPerfilModal empresa={empresa} perfis={perfisDisponiveis} onFechar={() => setVinculandoPerfil(false)}
          onSalvo={() => { setVinculandoPerfil(false); carregar(); toast('Perfil vinculado.', 'ok'); }} />
      )}
      {editandoExcecao && (
        <EditorExcecao empresa={empresa} alvo={editandoExcecao === 'novo' ? null : editandoExcecao} catalogo={catalogo}
          onFechar={() => setEditandoExcecao(null)} onSalvo={() => { setEditandoExcecao(null); carregar(); }} />
      )}
    </Modal>
  );
}

function VincularPerfilModal({ empresa, perfis, onFechar, onSalvo }: {
  empresa: string; perfis: Perfil[]; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [perfilId, setPerfilId] = useState(perfis[0]?.id ?? 0);
  const [vigenciaInicio, setVigenciaInicio] = useState('');
  const [vigenciaFim, setVigenciaFim] = useState('');
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarEmpresaPerfil(empresa, { perfilId, vigenciaInicio, vigenciaFim });
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo="Vincular perfil à empresa" onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Vincular'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="vp-perfil">Perfil *</label>
          <select id="vp-perfil" className="select" value={perfilId} onChange={(e) => setPerfilId(Number(e.target.value))}>
            {perfis.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
          </select></div>
        <div className="field narrow"><label htmlFor="vp-inicio">Vigência — início</label>
          <input id="vp-inicio" className="input" type="month" value={vigenciaInicio} onChange={(e) => setVigenciaInicio(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="vp-fim">Vigência — fim</label>
          <input id="vp-fim" className="input" type="month" value={vigenciaFim} onChange={(e) => setVigenciaFim(e.target.value)} /></div>
        <div className="hint go-largo">Deixe em branco para valer sempre (sem data de início/fim).</div>
      </div>
    </Modal>
  );
}

function EditorExcecao({ empresa, alvo, catalogo, onFechar, onSalvo }: {
  empresa: string; alvo: EmpresaExcecao | null; catalogo: AtivModelo[]; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [modeloId, setModeloId] = useState(alvo?.modeloId ?? catalogo[0]?.id ?? 0);
  const [s, setS] = useState<SobrescritaAtividade>(alvo?.sobrescrita ?? SOBRESCRITA_VAZIA);
  const [vigenciaInicio, setVigenciaInicio] = useState(alvo?.vigenciaInicio ?? '');
  const [vigenciaFim, setVigenciaFim] = useState(alvo?.vigenciaFim ?? '');
  const [motivo, setMotivo] = useState(alvo?.motivo ?? '');
  const [salvando, setSalvando] = useState(false);
  const campo = <K extends keyof SobrescritaAtividade>(k: K, v: SobrescritaAtividade[K]) => setS({ ...s, [k]: v });

  const salvar = async () => {
    setSalvando(true);
    try {
      const body: EmpresaExcecaoIn = { ...s, modeloId, vigenciaInicio, vigenciaFim, motivo };
      await catalogoApi.gravarEmpresaExcecao(empresa, body);
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Nova'} exceção pontual`} onFechar={onFechar}
      sub="Prioridade máxima na hierarquia — vale mesmo acima do que o perfil diz."
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando} onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="exc-modelo">Atividade *</label>
          <select id="exc-modelo" className="select" value={modeloId} disabled={!!alvo} onChange={(e) => setModeloId(Number(e.target.value))}>
            {catalogo.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
          </select></div>
        <div className="field go-largo"><label htmlFor="exc-motivo">Motivo *</label>
          <input id="exc-motivo" className="input" value={motivo} onChange={(e) => setMotivo(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="exc-inicio">Vigência — início</label>
          <input id="exc-inicio" className="input" type="month" value={vigenciaInicio} onChange={(e) => setVigenciaInicio(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="exc-fim">Vigência — fim</label>
          <input id="exc-fim" className="input" type="month" value={vigenciaFim} onChange={(e) => setVigenciaFim(e.target.value)} /></div>

        <div className="go-largo go-regra-bloco">
          <div className="hint">Prazo interno — não sobrescrito aqui herda do perfil/modelo</div>
          <EditorRegraVencimento idPrefixo="exc-int" valor={s.regraInterna} onChange={(r) => campo('regraInterna', r)} permiteHerdar />
        </div>
        <div className="go-largo go-regra-bloco">
          <div className="hint">Prazo legal — não sobrescrito aqui herda do perfil/modelo</div>
          <EditorRegraVencimento idPrefixo="exc-leg" valor={s.regraLegal} onChange={(r) => campo('regraLegal', r)} permiteHerdar permiteNenhum />
        </div>
      </div>
    </Modal>
  );
}
