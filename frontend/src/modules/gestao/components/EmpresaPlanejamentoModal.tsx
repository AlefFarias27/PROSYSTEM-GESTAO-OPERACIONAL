/**
 * Perfis vinculados a uma empresa (com vigência) e exceções pontuais dela (Planejamento de Atividades, Fase 1).
 * Acessado a partir da aba Empresas de Cadastros — é aqui que uma atividade do catálogo passa a valer de fato
 * para uma empresa: catálogo → perfil (Utilitários › Perfis) → **esta tela** (perfil → empresa) → Planejamento
 * mensal (a prévia só considera o que estiver vinculado aqui).
 */
import { useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { Modal, useToast } from '../../../components/ui';
import { usePodeEditar } from '../../../context/AcessoContext';
import EditorRegraVencimento from './EditorRegraVencimento';
import {
  SOBRESCRITA_VAZIA, descreverRegra, mesParaVigenciaFim, mesParaVigenciaInicio, vigenciaParaMes,
  type AtivModelo, type EmpresaEstabelecimento, type EmpresaExcecao,
  type EmpresaExcecaoIn, type EmpresaInscricao, type EmpresaParcelamento,
  type EmpresaPerfil, type Perfil, type Prefeitura, type SobrescritaAtividade,
} from '../core/tiposPlanejamento';
import type { EmpresaResponsavel } from '../core/tiposSetor';
import {
  ENQUADRAMENTOS_LUCRO_REAL, REGIMES_PIS_COFINS, ROTULO_ENQUADRAMENTO_LUCRO_REAL, ROTULO_REGIME_PIS_COFINS,
  ROTULO_TRIBUTACAO_LUCRO, TRIBUTACOES_LUCRO, TRIBUTOS_RECEITA,
  type EmpresaCodigoReceitaExcecao, type EnquadramentoLucroReal, type ParametrizacaoTributaria,
  type RegimePisCofins, type TributacaoLucro, type TributoReceita,
} from '../core/tiposTributario';
import { useGestao } from '../GestaoContext';
import { catalogoApi, mensagemErro } from '../services/catalogoApi';
import { setorApi } from '../services/setorApi';

interface Props {
  empresa: string;
  empresaNome: string;
  onFechar: () => void;
}

export default function EmpresaPlanejamentoModal({ empresa, empresaNome, onFechar }: Props) {
  const podeEditar = usePodeEditar();
  const { toast } = useToast();
  const { nomeUsuario } = useGestao();
  const [perfis, setPerfis] = useState<Perfil[]>([]);
  const [vinculos, setVinculos] = useState<EmpresaPerfil[] | null>(null);
  const [excecoes, setExcecoes] = useState<EmpresaExcecao[] | null>(null);
  const [responsaveis, setResponsaveis] = useState<EmpresaResponsavel[] | null>(null);
  const [inscricoes, setInscricoes] = useState<EmpresaInscricao[] | null>(null);
  const [estabelecimentos, setEstabelecimentos] = useState<EmpresaEstabelecimento[] | null>(null);
  const [parametrizacoes, setParametrizacoes] = useState<ParametrizacaoTributaria[] | null>(null);
  const [excecoesCodigoReceita, setExcecoesCodigoReceita] = useState<EmpresaCodigoReceitaExcecao[] | null>(null);
  const [parcelamentos, setParcelamentos] = useState<EmpresaParcelamento[] | null>(null);
  const [catalogo, setCatalogo] = useState<AtivModelo[]>([]);
  const [prefeituras, setPrefeituras] = useState<Prefeitura[]>([]);
  const [prefeituraIdsSel, setPrefeituraIdsSel] = useState<string[]>([]);
  const [competenciaGerar, setCompetenciaGerar] = useState('');
  const [gerandoPrefeituras, setGerandoPrefeituras] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [vinculandoPerfil, setVinculandoPerfil] = useState(false);
  const [editandoExcecao, setEditandoExcecao] = useState<EmpresaExcecao | 'novo' | null>(null);
  const [editandoResponsavel, setEditandoResponsavel] = useState<EmpresaResponsavel | 'novo' | null>(null);
  const [editandoInscricao, setEditandoInscricao] = useState<EmpresaInscricao | 'novo' | null>(null);
  const [editandoEstabelecimento, setEditandoEstabelecimento] = useState<EmpresaEstabelecimento | 'novo' | null>(null);
  const [editandoParametrizacao, setEditandoParametrizacao] = useState<ParametrizacaoTributaria | 'novo' | null>(null);
  const [editandoExcecaoCodigo, setEditandoExcecaoCodigo] = useState<EmpresaCodigoReceitaExcecao | 'novo' | null>(null);
  const [editandoParcelamento, setEditandoParcelamento] = useState<EmpresaParcelamento | 'novo' | null>(null);

  const carregar = () => {
    Promise.all([
      catalogoApi.perfis(), catalogoApi.empresaPerfis(empresa), catalogoApi.empresaExcecoes(empresa),
      catalogoApi.empresaInscricoes(empresa), catalogoApi.modelos(), catalogoApi.empresaEstabelecimentos(empresa),
      catalogoApi.parametrizacoesTributarias(empresa), catalogoApi.excecoesCodigoReceita(empresa),
      catalogoApi.empresaParcelamentos(empresa), catalogoApi.prefeituras(), catalogoApi.empresaPrefeituras(empresa),
      setorApi.empresaResponsaveis(empresa),
    ])
      .then(([p, v, e, i, m, est, param, excCodigo, parc, pref, prefSel, resp]) => {
        setPerfis(p); setVinculos(v); setExcecoes(e); setInscricoes(i); setCatalogo(m); setEstabelecimentos(est);
        setParametrizacoes(param); setExcecoesCodigoReceita(excCodigo); setParcelamentos(parc);
        setPrefeituras(pref); setPrefeituraIdsSel(prefSel.map(String)); setResponsaveis(resp);
        setErro(null);
      })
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

  const removerInscricao = async (id: number) => {
    if (!window.confirm('Remover esta inscrição estadual?')) return;
    try {
      await catalogoApi.excluirEmpresaInscricao(empresa, id);
      carregar();
      toast('Inscrição estadual removida.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const removerResponsavel = async (id: number) => {
    if (!window.confirm('Remover este responsável?')) return;
    try {
      const r = await setorApi.excluirEmpresaResponsavel(empresa, id);
      setResponsaveis(r);
      toast('Responsável removido.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const removerEstabelecimento = async (id: number) => {
    if (!window.confirm('Remover este estabelecimento?')) return;
    try {
      await catalogoApi.excluirEmpresaEstabelecimento(empresa, id);
      carregar();
      toast('Estabelecimento removido.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const removerParametrizacao = async (id: number) => {
    if (!window.confirm('Remover esta parametrização tributária?')) return;
    try {
      await catalogoApi.excluirParametrizacaoTributaria(empresa, id);
      carregar();
      toast('Parametrização tributária removida.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const removerExcecaoCodigoReceita = async (id: number) => {
    if (!window.confirm('Remover esta exceção de código de receita?')) return;
    try {
      await catalogoApi.excluirExcecaoCodigoReceita(empresa, id);
      carregar();
      toast('Exceção de código de receita removida.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const removerParcelamento = async (id: number) => {
    if (!window.confirm('Remover este parcelamento?')) return;
    try {
      await catalogoApi.excluirEmpresaParcelamento(empresa, id);
      carregar();
      toast('Parcelamento removido.', 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    }
  };

  const perfisDisponiveis = perfis.filter((p) => p.ativo && !(vinculos ?? []).some((v) => v.perfilId === p.id));

  const gerarPrefeituras = async () => {
    if (!competenciaGerar) return;
    setGerandoPrefeituras(true);
    try {
      const r = await catalogoApi.gravarEmpresaPrefeituras(empresa, prefeituraIdsSel.map(Number), competenciaGerar);
      toast(r.ocorrenciasAtualizadas
        ? `Checklist gerado em ${r.ocorrenciasAtualizadas} ocorrência(s) pendente(s) de ${competenciaGerar}.`
        : `Seleção salva. Nenhuma ocorrência pendente em ${competenciaGerar} para atualizar agora.`, 'ok');
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setGerandoPrefeituras(false);
    }
  };

  return (
    <Modal aberto largo titulo={`Perfis, exceções, inscrições e estabelecimentos · ${empresaNome}`} onFechar={onFechar}
      sub="É aqui que uma atividade do catálogo passa a valer de fato para esta empresa."
      rodape={<button type="button" className="btn" onClick={onFechar}>Fechar</button>}>
      {erro && <div className="notice err">{erro}</div>}

      <div className="row spread">
        <div className="hint">Perfis vinculados</div>
        <button type="button" className="btn small primary" disabled={!podeEditar || !perfisDisponiveis.length} onClick={() => setVinculandoPerfil(true)}>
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
                      <button type="button" className="btn small primary" disabled={!podeEditar} onClick={() => void decidir(v, 'vinculada')}>Confirmar</button>
                      <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void decidir(v, 'nao_aplica')}>Não se aplica</button>
                    </>
                  )}
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void removerPerfil(v.id)}>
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
        <button type="button" className="btn small primary" disabled={!podeEditar || !catalogo.length} onClick={() => setEditandoExcecao('novo')}>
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
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoExcecao(e)}>Editar</button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void removerExcecao(e.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
            {excecoes && !excecoes.length && <tr><td className="empty-cell" colSpan={5}>Nenhuma exceção para esta empresa.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="row spread section-gap">
        <div className="hint">Responsável pela empresa (pessoa, com vigência)</div>
        <button type="button" className="btn small primary" disabled={!podeEditar} onClick={() => setEditandoResponsavel('novo')}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Adicionar
        </button>
      </div>
      <div className="twrap section-gap">
        <table className="t">
          <thead><tr><th>Responsável</th><th>Vigência</th><th /></tr></thead>
          <tbody>
            {(responsaveis ?? []).map((r) => (
              <tr key={r.id}>
                <td className="go-titulo">{nomeUsuario(r.responsavel)}</td>
                <td>{r.vigenciaInicio || r.vigenciaFim ? `${r.vigenciaInicio || '—'} até ${r.vigenciaFim || '—'}` : 'sempre'}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoResponsavel(r)}>Editar</button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void removerResponsavel(r.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
            {responsaveis && !responsaveis.length && <tr><td className="empty-cell" colSpan={3}>Nenhum responsável cadastrado para esta empresa.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="row spread section-gap">
        <div className="hint">Inscrições estaduais (GIA-ST e outras obrigações por estado)</div>
        <button type="button" className="btn small primary" disabled={!podeEditar} onClick={() => setEditandoInscricao('novo')}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Adicionar
        </button>
      </div>
      <div className="twrap section-gap">
        <table className="t">
          <thead><tr><th>UF</th><th>Inscrição</th><th>Vigência</th><th /></tr></thead>
          <tbody>
            {(inscricoes ?? []).slice().sort((a, b) => a.uf.localeCompare(b.uf)).map((i) => (
              <tr key={i.id}>
                <td className="mono">{i.uf}</td>
                <td className="mono">{i.inscricao}</td>
                <td>{i.vigenciaInicio || i.vigenciaFim ? `${i.vigenciaInicio || '—'} até ${i.vigenciaFim || '—'}` : 'sempre'}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoInscricao(i)}>Editar</button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void removerInscricao(i.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
            {inscricoes && !inscricoes.length && <tr><td className="empty-cell" colSpan={4}>Nenhuma inscrição estadual cadastrada.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="row spread section-gap">
        <div className="hint">Estabelecimentos (CNPJ completo por filial — obrigações entregues por filial, ex.: SPED ICMS/IPI)</div>
        <button type="button" className="btn small primary" disabled={!podeEditar} onClick={() => setEditandoEstabelecimento('novo')}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Adicionar
        </button>
      </div>
      <div className="twrap section-gap">
        <table className="t">
          <thead><tr><th>CNPJ</th><th>UF</th><th>Apelido</th><th /></tr></thead>
          <tbody>
            {(estabelecimentos ?? []).slice().sort((a, b) => a.cnpj.localeCompare(b.cnpj)).map((e) => (
              <tr key={e.id}>
                <td className="mono">{e.cnpj}</td>
                <td className="mono">{e.uf}</td>
                <td>{e.apelido}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoEstabelecimento(e)}>Editar</button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void removerEstabelecimento(e.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
            {estabelecimentos && !estabelecimentos.length && <tr><td className="empty-cell" colSpan={4}>Nenhum estabelecimento cadastrado.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="row spread section-gap">
        <div className="hint">Parametrização tributária (regime do MIT por ano-calendário)</div>
        <button type="button" className="btn small primary" disabled={!podeEditar} onClick={() => setEditandoParametrizacao('novo')}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Adicionar
        </button>
      </div>
      <div className="twrap section-gap">
        <table className="t">
          <thead><tr><th>Ano</th><th>Tributação do lucro</th><th>Enquadramento</th><th>Regime PIS/COFINS</th>
            <th>Vigência</th><th>Observações</th><th /></tr></thead>
          <tbody>
            {(parametrizacoes ?? []).slice().sort((a, b) => b.vigenciaInicio.localeCompare(a.vigenciaInicio)).map((p) => (
              <tr key={p.id}>
                <td>{p.anoCalendario}</td>
                <td>{ROTULO_TRIBUTACAO_LUCRO[p.tributacaoLucro]}</td>
                <td>{ROTULO_ENQUADRAMENTO_LUCRO_REAL[p.enquadramentoLucroReal]}</td>
                <td>{ROTULO_REGIME_PIS_COFINS[p.regimePisCofins]}</td>
                <td>{p.vigenciaInicio}{p.vigenciaFim ? ` a ${p.vigenciaFim}` : ' (vigente)'}</td>
                <td className="hint">{p.observacoes}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoParametrizacao(p)}>Editar</button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void removerParametrizacao(p.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
            {parametrizacoes && !parametrizacoes.length && <tr><td className="empty-cell" colSpan={7}>Nenhuma parametrização tributária cadastrada.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="row spread section-gap">
        <div className="hint">Exceções de código de receita (checagem secundária do MIT, por tributo)</div>
        <button type="button" className="btn small primary" disabled={!podeEditar} onClick={() => setEditandoExcecaoCodigo('novo')}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Adicionar
        </button>
      </div>
      <div className="twrap section-gap">
        <table className="t">
          <thead><tr><th>Tributo</th><th>Código</th><th>Vigência</th><th>Motivo</th><th /></tr></thead>
          <tbody>
            {(excecoesCodigoReceita ?? []).map((e) => (
              <tr key={e.id}>
                <td>{e.tributo}</td>
                <td className="mono">{e.codigo}</td>
                <td>{e.vigenciaInicio || e.vigenciaFim ? `${e.vigenciaInicio || '—'} até ${e.vigenciaFim || '—'}` : 'sempre'}</td>
                <td className="hint">{e.motivo}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoExcecaoCodigo(e)}>Editar</button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void removerExcecaoCodigoReceita(e.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
            {excecoesCodigoReceita && !excecoesCodigoReceita.length && <tr><td className="empty-cell" colSpan={5}>Nenhuma exceção cadastrada.</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="row spread section-gap">
        <div className="hint">Parcelamentos (total de parcelas e mês inicial — pagas/faltam calculados sozinhos)</div>
        <button type="button" className="btn small primary" disabled={!podeEditar || !catalogo.length} onClick={() => setEditandoParcelamento('novo')}>
          <Plus size={13} strokeWidth={1.75} aria-hidden /> Adicionar
        </button>
      </div>
      <div className="twrap section-gap">
        <table className="t">
          <thead><tr><th>Atividade</th><th>Nº do parcelamento</th><th>Total</th><th>Mês inicial</th>
            <th>Pagas</th><th>Faltam</th><th>Observações</th><th /></tr></thead>
          <tbody>
            {(parcelamentos ?? []).map((p) => (
              <tr key={p.id}>
                <td className="go-titulo">{p.modeloNome}</td>
                <td>{p.numeroParcelamento}</td>
                <td>{p.totalParcelas}</td>
                <td>{p.mesInicio}</td>
                <td>{p.parcelasPagas}</td>
                <td>{p.parcelasFaltam}</td>
                <td className="hint">{p.observacoes}</td>
                <td className="go-acoes">
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => setEditandoParcelamento(p)}>Editar</button>
                  <button type="button" className="btn small ghost" disabled={!podeEditar} onClick={() => void removerParcelamento(p.id)}>
                    <Trash2 size={13} strokeWidth={1.75} aria-hidden />
                  </button>
                </td>
              </tr>
            ))}
            {parcelamentos && !parcelamentos.length && <tr><td className="empty-cell" colSpan={8}>Nenhum parcelamento cadastrado.</td></tr>}
          </tbody>
        </table>
      </div>

      {catalogo.some((m) => m.checklistPrefeituras) && (
        <>
          <div className="row spread section-gap">
            <div className="hint">Prefeituras onde esta empresa presta serviço (ex.: Encerramento de ISS)</div>
          </div>
          <div className="fields go-form section-gap">
            <div className="field go-largo">
              {(() => {
                const ativas = prefeituras.filter((p) => p.ativa);
                const idsAtivas = ativas.map((p) => String(p.id));
                return (
                  <>
                    <div className="row" style={{ marginBottom: 6 }}>
                      <button type="button" className="btn small" disabled={!podeEditar || !ativas.length}
                        onClick={() => setPrefeituraIdsSel(idsAtivas)}>Marcar todas</button>
                      <button type="button" className="btn small" disabled={!podeEditar || !prefeituraIdsSel.length}
                        onClick={() => setPrefeituraIdsSel([])}>Desmarcar todas</button>
                    </div>
                    <div className="dd-list" style={{ maxHeight: 220, border: '1px solid var(--line)', borderRadius: 10 }}>
                      {ativas.map((p) => {
                        const id = String(p.id);
                        return (
                          <label key={p.id} className="dd-opt">
                            <input type="checkbox" disabled={!podeEditar} checked={prefeituraIdsSel.includes(id)}
                              onChange={() => setPrefeituraIdsSel((sel) => sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id])} />
                            <span>{p.nome} ({p.uf})</span>
                          </label>
                        );
                      })}
                      {!ativas.length && <div className="dd-opt muted">Nenhuma prefeitura ativa cadastrada.</div>}
                    </div>
                    <div className="hint">{prefeituraIdsSel.length} de {ativas.length} selecionada(s).</div>
                  </>
                );
              })()}
            </div>
            <div className="field narrow"><label htmlFor="pref-competencia">Competência a gerar</label>
              <input id="pref-competencia" className="input" type="month" value={competenciaGerar}
                onChange={(e) => setCompetenciaGerar(e.target.value)} /></div>
            <div className="field">
              <button type="button" className="btn primary" disabled={!podeEditar || gerandoPrefeituras || !competenciaGerar}
                onClick={() => { void gerarPrefeituras(); }}>
                {gerandoPrefeituras ? 'Gerando…' : 'Gerar checklist nas ocorrências pendentes da competência'}
              </button>
            </div>
            <div className="hint go-largo">Sem nenhuma selecionada, o checklist usa todo o cadastro global de prefeituras ativas.
              "Gerar" substitui o checklist só das ocorrências ainda pendentes (sem trabalho registrado) da competência
              escolhida — em andamento, concluídas etc. nunca são tocadas, nem ocorrências de outros meses; ocorrências
              novas (qualquer mês) já nascem com esta seleção.</div>
          </div>
        </>
      )}

      {vinculandoPerfil && (
        <VincularPerfilModal empresa={empresa} perfis={perfisDisponiveis} onFechar={() => setVinculandoPerfil(false)}
          onSalvo={() => { setVinculandoPerfil(false); carregar(); toast('Perfil vinculado.', 'ok'); }} />
      )}
      {editandoExcecao && (
        <EditorExcecao empresa={empresa} alvo={editandoExcecao === 'novo' ? null : editandoExcecao} catalogo={catalogo}
          onFechar={() => setEditandoExcecao(null)} onSalvo={() => { setEditandoExcecao(null); carregar(); }} />
      )}
      {editandoResponsavel && (
        <EditorResponsavel empresa={empresa} alvo={editandoResponsavel === 'novo' ? null : editandoResponsavel}
          onFechar={() => setEditandoResponsavel(null)}
          onSalvo={(r) => { setEditandoResponsavel(null); setResponsaveis(r); toast('Responsável salvo.', 'ok'); }} />
      )}
      {editandoInscricao && (
        <EditorInscricao empresa={empresa} alvo={editandoInscricao === 'novo' ? null : editandoInscricao}
          onFechar={() => setEditandoInscricao(null)}
          onSalvo={() => { setEditandoInscricao(null); carregar(); toast('Inscrição estadual salva.', 'ok'); }} />
      )}
      {editandoEstabelecimento && (
        <EditorEstabelecimento empresa={empresa} alvo={editandoEstabelecimento === 'novo' ? null : editandoEstabelecimento}
          onFechar={() => setEditandoEstabelecimento(null)}
          onSalvo={() => { setEditandoEstabelecimento(null); carregar(); toast('Estabelecimento salvo.', 'ok'); }} />
      )}
      {editandoParametrizacao && (
        <EditorParametrizacao empresa={empresa} alvo={editandoParametrizacao === 'novo' ? null : editandoParametrizacao}
          onFechar={() => setEditandoParametrizacao(null)}
          onSalvo={() => { setEditandoParametrizacao(null); carregar(); toast('Parametrização tributária salva.', 'ok'); }} />
      )}
      {editandoExcecaoCodigo && (
        <EditorExcecaoCodigoReceita empresa={empresa} alvo={editandoExcecaoCodigo === 'novo' ? null : editandoExcecaoCodigo}
          onFechar={() => setEditandoExcecaoCodigo(null)}
          onSalvo={() => { setEditandoExcecaoCodigo(null); carregar(); toast('Exceção de código de receita salva.', 'ok'); }} />
      )}
      {editandoParcelamento && (
        <EditorParcelamento empresa={empresa} alvo={editandoParcelamento === 'novo' ? null : editandoParcelamento} catalogo={catalogo}
          onFechar={() => setEditandoParcelamento(null)}
          onSalvo={() => { setEditandoParcelamento(null); carregar(); toast('Parcelamento salvo.', 'ok'); }} />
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
      await catalogoApi.gravarEmpresaPerfil(empresa, {
        perfilId, vigenciaInicio: mesParaVigenciaInicio(vigenciaInicio), vigenciaFim: mesParaVigenciaFim(vigenciaFim),
      });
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
  const [vigenciaInicio, setVigenciaInicio] = useState(vigenciaParaMes(alvo?.vigenciaInicio ?? ''));
  const [vigenciaFim, setVigenciaFim] = useState(vigenciaParaMes(alvo?.vigenciaFim ?? ''));
  const [motivo, setMotivo] = useState(alvo?.motivo ?? '');
  const [salvando, setSalvando] = useState(false);
  const campo = <K extends keyof SobrescritaAtividade>(k: K, v: SobrescritaAtividade[K]) => setS({ ...s, [k]: v });

  const salvar = async () => {
    setSalvando(true);
    try {
      const body: EmpresaExcecaoIn = {
        ...s, modeloId, motivo,
        vigenciaInicio: mesParaVigenciaInicio(vigenciaInicio), vigenciaFim: mesParaVigenciaFim(vigenciaFim),
      };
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

function EditorResponsavel({ empresa, alvo, onFechar, onSalvo }: {
  empresa: string; alvo: EmpresaResponsavel | null; onFechar: () => void; onSalvo: (r: EmpresaResponsavel[]) => void;
}) {
  const { toast } = useToast();
  const { contexto, nomeUsuario } = useGestao();
  const usuarios = contexto?.usuarios ?? [];
  const [responsavel, setResponsavel] = useState(alvo?.responsavel ?? usuarios[0]?.username ?? '');
  const [mesInicio, setMesInicio] = useState(alvo ? vigenciaParaMes(alvo.vigenciaInicio) : '');
  const [mesFim, setMesFim] = useState(alvo ? vigenciaParaMes(alvo.vigenciaFim) : '');
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      const r = await setorApi.gravarEmpresaResponsavel(empresa, {
        responsavel, vigenciaInicio: mesParaVigenciaInicio(mesInicio), vigenciaFim: mesParaVigenciaFim(mesFim),
      });
      onSalvo(r);
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Novo'} responsável`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || !responsavel}
            onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="resp-usuario">Responsável *</label>
          <select id="resp-usuario" className="select" value={responsavel} onChange={(e) => setResponsavel(e.target.value)}>
            {usuarios.map((u) => <option key={u.username} value={u.username}>{nomeUsuario(u.username)}</option>)}
          </select></div>
        <div className="field narrow"><label htmlFor="resp-inicio">Vigência — início</label>
          <input id="resp-inicio" className="input" type="month" value={mesInicio} onChange={(e) => setMesInicio(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="resp-fim">Vigência — fim</label>
          <input id="resp-fim" className="input" type="month" value={mesFim} onChange={(e) => setMesFim(e.target.value)} /></div>
        <div className="hint go-largo">Deixe em branco para valer sempre. Para uma troca de responsável, use um
          início diferente — não precisa fechar a vigência da linha anterior.</div>
      </div>
    </Modal>
  );
}

function EditorInscricao({ empresa, alvo, onFechar, onSalvo }: {
  empresa: string; alvo: EmpresaInscricao | null; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [uf, setUf] = useState(alvo?.uf ?? '');
  const [inscricao, setInscricao] = useState(alvo?.inscricao ?? '');
  const [vigenciaInicio, setVigenciaInicio] = useState(alvo?.vigenciaInicio ?? '');
  const [vigenciaFim, setVigenciaFim] = useState(alvo?.vigenciaFim ?? '');
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarEmpresaInscricao(empresa, { uf, inscricao, vigenciaInicio, vigenciaFim });
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Nova'} inscrição estadual`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || uf.length !== 2 || !inscricao}
            onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field narrow"><label htmlFor="insc-uf">UF *</label>
          <input id="insc-uf" className="input" maxLength={2} value={uf} disabled={!!alvo}
            onChange={(e) => setUf(e.target.value.toUpperCase())} /></div>
        <div className="field go-largo"><label htmlFor="insc-numero">Número da inscrição *</label>
          <input id="insc-numero" className="input" value={inscricao} onChange={(e) => setInscricao(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="insc-inicio">Vigência — início</label>
          <input id="insc-inicio" className="input" type="month" value={vigenciaInicio} onChange={(e) => setVigenciaInicio(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="insc-fim">Vigência — fim</label>
          <input id="insc-fim" className="input" type="month" value={vigenciaFim} onChange={(e) => setVigenciaFim(e.target.value)} /></div>
        <div className="hint go-largo">Deixe em branco para valer sempre. Para encerrar a vigência em uso, edite-a mantendo
          o mesmo início e preenchendo o fim; para uma inscrição nova no mesmo estado, use um início diferente.</div>
      </div>
    </Modal>
  );
}

function EditorEstabelecimento({ empresa, alvo, onFechar, onSalvo }: {
  empresa: string; alvo: EmpresaEstabelecimento | null; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [cnpj, setCnpj] = useState(alvo?.cnpj ?? '');
  const [uf, setUf] = useState(alvo?.uf ?? '');
  const [apelido, setApelido] = useState(alvo?.apelido ?? '');
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarEmpresaEstabelecimento(empresa, { cnpj, uf, apelido, foccoEmpresaId: alvo?.foccoEmpresaId ?? null });
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Novo'} estabelecimento`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || !cnpj || !apelido}
            onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="estab-cnpj">CNPJ completo (14 dígitos) *</label>
          <input id="estab-cnpj" className="input" value={cnpj} disabled={!!alvo} onChange={(e) => setCnpj(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="estab-uf">UF</label>
          <input id="estab-uf" className="input" maxLength={2} value={uf} onChange={(e) => setUf(e.target.value.toUpperCase())} /></div>
        <div className="field go-largo"><label htmlFor="estab-apelido">Apelido *</label>
          <input id="estab-apelido" className="input" placeholder="ex.: Filial Maranhão" value={apelido}
            onChange={(e) => setApelido(e.target.value)} /></div>
      </div>
    </Modal>
  );
}

function EditorParametrizacao({ empresa, alvo, onFechar, onSalvo }: {
  empresa: string; alvo: ParametrizacaoTributaria | null; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [anoCalendario, setAnoCalendario] = useState(alvo?.anoCalendario ?? new Date().getFullYear());
  const [tributacaoLucro, setTributacaoLucro] = useState<TributacaoLucro>(alvo?.tributacaoLucro ?? '3');
  const [enquadramentoLucroReal, setEnquadramentoLucroReal] = useState<EnquadramentoLucroReal>(alvo?.enquadramentoLucroReal ?? '');
  const [regimePisCofins, setRegimePisCofins] = useState<RegimePisCofins>(alvo?.regimePisCofins ?? '1');
  const [vigenciaInicio, setVigenciaInicio] = useState(alvo?.vigenciaInicio ?? '');
  const [vigenciaFim, setVigenciaFim] = useState(alvo?.vigenciaFim ?? '');
  const [observacoes, setObservacoes] = useState(alvo?.observacoes ?? '');
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarParametrizacaoTributaria(empresa, {
        anoCalendario, tributacaoLucro, enquadramentoLucroReal, regimePisCofins, vigenciaInicio, vigenciaFim, observacoes,
      });
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Nova'} parametrização tributária`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || !vigenciaInicio}
            onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field narrow"><label htmlFor="param-ano">Ano</label>
          <input id="param-ano" className="input" type="number" value={anoCalendario} onChange={(e) => setAnoCalendario(Number(e.target.value))} /></div>
        <div className="field"><label htmlFor="param-tributacao">Tributação do lucro</label>
          <select id="param-tributacao" className="select" value={tributacaoLucro} onChange={(e) => setTributacaoLucro(e.target.value as TributacaoLucro)}>
            {TRIBUTACOES_LUCRO.map((t) => <option key={t} value={t}>{ROTULO_TRIBUTACAO_LUCRO[t]}</option>)}
          </select></div>
        <div className="field"><label htmlFor="param-enquadramento">Enquadramento</label>
          <select id="param-enquadramento" className="select" value={enquadramentoLucroReal}
            onChange={(e) => setEnquadramentoLucroReal(e.target.value as EnquadramentoLucroReal)}>
            {ENQUADRAMENTOS_LUCRO_REAL.map((o) => <option key={o} value={o}>{ROTULO_ENQUADRAMENTO_LUCRO_REAL[o]}</option>)}
          </select></div>
        <div className="field"><label htmlFor="param-regime">Regime PIS/COFINS</label>
          <select id="param-regime" className="select" value={regimePisCofins} onChange={(e) => setRegimePisCofins(e.target.value as RegimePisCofins)}>
            {REGIMES_PIS_COFINS.map((r) => <option key={r} value={r}>{ROTULO_REGIME_PIS_COFINS[r]}</option>)}
          </select></div>
        <div className="field narrow"><label htmlFor="param-inicio">Vigência — início *</label>
          <input id="param-inicio" className="input" type="month" value={vigenciaInicio} onChange={(e) => setVigenciaInicio(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="param-fim">Vigência — fim (p/ encerrar)</label>
          <input id="param-fim" className="input" type="month" value={vigenciaFim} onChange={(e) => setVigenciaFim(e.target.value)} /></div>
        <div className="field go-largo"><label htmlFor="param-obs">Observações</label>
          <input id="param-obs" className="input" value={observacoes} onChange={(e) => setObservacoes(e.target.value)} /></div>
        <div className="hint go-largo">Para encerrar uma vigência em uso, repita o mesmo "Vigência início" dela e preencha o "Vigência fim";
          para um regime novo, use um "Vigência início" diferente. Nunca é possível editar um exercício já encerrado.</div>
      </div>
    </Modal>
  );
}

function EditorExcecaoCodigoReceita({ empresa, alvo, onFechar, onSalvo }: {
  empresa: string; alvo: EmpresaCodigoReceitaExcecao | null; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [tributo, setTributo] = useState<TributoReceita>(alvo?.tributo ?? 'IRPJ');
  const [codigo, setCodigo] = useState(alvo?.codigo ?? '');
  const [vigenciaInicio, setVigenciaInicio] = useState(alvo?.vigenciaInicio ?? '');
  const [vigenciaFim, setVigenciaFim] = useState(alvo?.vigenciaFim ?? '');
  const [motivo, setMotivo] = useState(alvo?.motivo ?? '');
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarExcecaoCodigoReceita(empresa, { tributo, codigo, vigenciaInicio, vigenciaFim, motivo });
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Nova'} exceção de código de receita`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || !codigo || !motivo}
            onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field"><label htmlFor="exccod-tributo">Tributo</label>
          <select id="exccod-tributo" className="select" value={tributo} disabled={!!alvo} onChange={(e) => setTributo(e.target.value as TributoReceita)}>
            {TRIBUTOS_RECEITA.map((t) => <option key={t} value={t}>{t}</option>)}
          </select></div>
        <div className="field"><label htmlFor="exccod-codigo">Código esperado *</label>
          <input id="exccod-codigo" className="input" value={codigo} onChange={(e) => setCodigo(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="exccod-inicio">Vigência — início</label>
          <input id="exccod-inicio" className="input" type="month" value={vigenciaInicio} onChange={(e) => setVigenciaInicio(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="exccod-fim">Vigência — fim</label>
          <input id="exccod-fim" className="input" type="month" value={vigenciaFim} onChange={(e) => setVigenciaFim(e.target.value)} /></div>
        <div className="field go-largo"><label htmlFor="exccod-motivo">Motivo *</label>
          <input id="exccod-motivo" className="input" value={motivo} onChange={(e) => setMotivo(e.target.value)} /></div>
        <div className="hint go-largo">Deixe a vigência em branco para valer sempre.</div>
      </div>
    </Modal>
  );
}

function EditorParcelamento({ empresa, alvo, catalogo, onFechar, onSalvo }: {
  empresa: string; alvo: EmpresaParcelamento | null; catalogo: AtivModelo[]; onFechar: () => void; onSalvo: () => void;
}) {
  const { toast } = useToast();
  const [modeloId, setModeloId] = useState(alvo?.modeloId ?? catalogo[0]?.id ?? 0);
  const [numeroParcelamento, setNumeroParcelamento] = useState(alvo?.numeroParcelamento ?? '');
  const [totalParcelas, setTotalParcelas] = useState(alvo?.totalParcelas ?? 1);
  const [mesInicio, setMesInicio] = useState(alvo?.mesInicio ?? '');
  const [observacoes, setObservacoes] = useState(alvo?.observacoes ?? '');
  const [salvando, setSalvando] = useState(false);

  const salvar = async () => {
    setSalvando(true);
    try {
      await catalogoApi.gravarEmpresaParcelamento(empresa, { modeloId, numeroParcelamento, totalParcelas, mesInicio, observacoes });
      onSalvo();
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal aberto titulo={`${alvo ? 'Editar' : 'Novo'} parcelamento`} onFechar={onFechar}
      rodape={(
        <>
          <button type="button" className="btn" onClick={onFechar}>Cancelar</button>
          <button type="button" className="btn primary" disabled={salvando || !mesInicio || totalParcelas < 1}
            onClick={() => { void salvar(); }}>{salvando ? 'Salvando…' : 'Salvar'}</button>
        </>
      )}>
      <div className="fields go-form">
        <div className="field go-largo"><label htmlFor="parc-modelo">Atividade *</label>
          <select id="parc-modelo" className="select" value={modeloId} disabled={!!alvo} onChange={(e) => setModeloId(Number(e.target.value))}>
            {catalogo.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
          </select></div>
        <div className="field narrow"><label htmlFor="parc-numero">Nº do parcelamento</label>
          <input id="parc-numero" className="input" value={numeroParcelamento} onChange={(e) => setNumeroParcelamento(e.target.value)} /></div>
        <div className="field narrow"><label htmlFor="parc-total">Total de parcelas *</label>
          <input id="parc-total" className="input" type="number" min={1} value={totalParcelas}
            onChange={(e) => setTotalParcelas(Number(e.target.value))} /></div>
        <div className="field narrow"><label htmlFor="parc-inicio">Mês da 1ª parcela *</label>
          <input id="parc-inicio" className="input" type="month" value={mesInicio} onChange={(e) => setMesInicio(e.target.value)} /></div>
        <div className="field go-largo"><label htmlFor="parc-obs">Observações</label>
          <input id="parc-obs" className="input" value={observacoes} onChange={(e) => setObservacoes(e.target.value)} /></div>
      </div>
    </Modal>
  );
}
