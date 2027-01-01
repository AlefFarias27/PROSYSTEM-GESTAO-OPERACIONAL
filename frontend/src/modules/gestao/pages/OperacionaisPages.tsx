/**
 * Telas operacionais da Gestão Operacional: certificados digitais, obrigações fiscais, processos Tramita e
 * intimações fiscais (o fechamento contábil é a árvore do balancete, `BalancetePage`). Mostram o que a pessoa pode ver (a API filtra); o responsável conclui
 * as ocorrências e atualiza o acompanhamento dos seus registros; o gestor faz o mesmo em todos e abre o
 * cadastro pelo «Editar». O cadastro novo fica em Utilitários › Gestão Operacional › Cadastros.
 */
import { useMemo, useState, type ReactNode } from 'react';
import { Check, History, MessageSquareText, Pencil, RefreshCw } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { usePodeEditar } from '../../../context/AcessoContext';
import { useGestao } from '../GestaoContext';
import { AcompanharModal, ComentariosAtividadeModal, ConcluirModal, HistoricoModal } from '../components/AcoesModais';
import { BarraFiltros, Carregando, Prazo, SituacaoTag } from '../components/Comuns';
import FormularioModal, { type Alvo } from '../components/FormularioModal';
import { FILTROS_VAZIOS, filtrar, filtroAtivo, filtrosDaUrl, type FiltrosEstado } from '../core/filtros';
import {
  dataBr, situacaoAtividade, situacaoCertificado, situacaoIntimacao, situacaoProcesso,
} from '../core/situacao';
import {
  SITUACOES_INTIMACAO, SITUACOES_PROCESSO, type Atividade, type Intimacao, type Processo,
} from '../core/tipos';

function Tela({ titulo, sub, children }: { titulo: string; sub: string; children: ReactNode }) {
  return (
    <div className="stack go">
      <Carregando>
        <div className="card go-cab">
          <div className="card-h"><div><h2>{titulo}</h2><div className="sub">{sub}</div></div></div>
        </div>
        {children}
      </Carregando>
    </div>
  );
}

const Vazio = ({ colunas, filtrado }: { colunas: number; filtrado: boolean }) => (
  <tr><td className="empty-cell" colSpan={colunas}>{filtrado ? 'Nenhum registro com estes filtros.' : 'Nenhum registro na sua visão.'}</td></tr>
);

const BotaoEditar = ({ onClick }: { onClick: () => void }) => (
  <button type="button" className="btn small ghost" onClick={onClick} title="Abrir o cadastro (gestor)"><Pencil size={13} strokeWidth={1.75} aria-hidden /> Editar</button>
);

// ---------------------------------------------------------------- certificados ----
export function CertificadosPage() {
  return (
    <Tela titulo="Certificados digitais" sub="Validade de cada certificado por empresa: vence em até 30 dias = a vencer.">
      <Certificados />
    </Tela>
  );
}

function Certificados() {
  const { registros, contexto, nomeUsuario, nomeEmpresa } = useGestao();
  const [params] = useSearchParams();
  const [f, setF] = useState<FiltrosEstado>(() => filtrosDaUrl(params));
  const [editar, setEditar] = useState<Alvo | null>(null);
  const lista = useMemo(() => filtrar(registros?.certificados ?? [], f, {
    texto: (c) => `${c.nome} ${c.tipo} ${c.obs} ${nomeEmpresa(c.empresa, c.empresaNome)} ${nomeUsuario(c.responsavel)}`,
    empresa: (c) => c.empresa, situacao: (c) => situacaoCertificado(c).rotulo, prazo: (c) => c.validade, responsavel: (c) => c.responsavel,
  }), [registros, f, nomeEmpresa, nomeUsuario]);
  return (
    <>
      <BarraFiltros f={f} setF={setF} situacoes={['Vigente', 'A vencer', 'Vencido']} rotuloPrazo="Validade" />
      <div className="card tight">
        <div className="twrap tall">
          <table className="t">
            <thead><tr><th>Certificado</th><th>Empresa</th><th>Tipo</th><th>Validade</th><th>Responsável</th><th>Situação</th>{contexto?.gestor && <th />}</tr></thead>
            <tbody>
              {lista.map((c) => (
                <tr key={c.id}>
                  <td className="go-titulo">{c.nome}{c.obs && <div className="hint go-obs">{c.obs}</div>}</td>
                  <td className="go-emp">{nomeEmpresa(c.empresa, c.empresaNome)}</td>
                  <td>{c.tipo}</td>
                  <td><Prazo data={c.validade} /></td>
                  <td>{nomeUsuario(c.responsavel)}</td>
                  <td><SituacaoTag s={situacaoCertificado(c)} /></td>
                  {contexto?.gestor && <td className="go-acoes"><BotaoEditar onClick={() => setEditar({ tipo: 'certificado', item: c })} /></td>}
                </tr>
              ))}
              {!lista.length && <Vazio colunas={7} filtrado={filtroAtivo(f)} />}
            </tbody>
          </table>
        </div>
      </div>
      {editar && <FormularioModal alvo={editar} onFechar={() => setEditar(null)} />}
    </>
  );
}

// ---------------------------------------------------------------- atividades ----
export function AtividadesPage() {
  return (
    <Tela titulo="Obrigações fiscais"
      sub="Rotinas recorrentes por empresa e obrigação. Concluir grava quem e quando e passa o vencimento para o período seguinte.">
      <Atividades />
    </Tela>
  );
}

function Atividades() {
  const { registros, contexto, nomeUsuario, nomeEmpresa, podeMexer } = useGestao();
  const podeEditar = usePodeEditar();
  const [f, setF] = useState<FiltrosEstado>(FILTROS_VAZIOS);
  const [concluir, setConcluir] = useState<Atividade | null>(null);
  const [historico, setHistorico] = useState<Atividade | null>(null);
  const [comentar, setComentar] = useState<Atividade | null>(null);
  const [editar, setEditar] = useState<Alvo | null>(null);
  const lista = useMemo(() => filtrar(registros?.atividades ?? [], f, {
    texto: (a) => `${a.descricao} ${a.obrigacaoNome} ${a.obs} ${nomeEmpresa(a.empresa, a.empresaNome)} ${nomeUsuario(a.responsavel)}`,
    empresa: (a) => a.empresa, situacao: (a) => situacaoAtividade(a).rotulo, prazo: (a) => a.proximoVencimento,
    responsavel: (a) => a.responsavel,
  }), [registros, f, nomeEmpresa, nomeUsuario]);
  return (
    <>
      <BarraFiltros f={f} setF={setF} situacoes={['Em atraso', 'Vence hoje', 'A vencer', 'Programada']} rotuloPrazo="Vencimento" />
      <div className="card tight">
        <div className="twrap tall">
          <table className="t">
            <thead>
              <tr>
                <th>Atividade</th><th>Empresa</th><th>Obrigação</th><th>Responsável</th>
                <th>Vencimento</th><th>Última conclusão</th><th>Situação</th><th />
              </tr>
            </thead>
            <tbody>
              {lista.map((a) => (
                <tr key={a.id}>
                  <td className="go-titulo">{a.descricao}{a.obs && <div className="hint go-obs">{a.obs}</div>}</td>
                  <td className="go-emp">{nomeEmpresa(a.empresa, a.empresaNome)}</td>
                  <td className="go-conta-cel">{a.obrigacaoNome || '—'}</td>
                  <td>{nomeUsuario(a.responsavel)}</td>
                  <td><Prazo data={a.proximoVencimento} /><div className="hint">{a.periodicidade}</div></td>
                  <td>{a.ultimaConclusao
                    ? <span title={a.ultimaConclusao.obs || undefined}>{dataBr(a.ultimaConclusao.concluidoEm)}<div className="hint">{nomeUsuario(a.ultimaConclusao.concluidoPor)}</div></span>
                    : <span className="hint">—</span>}</td>
                  <td><SituacaoTag s={situacaoAtividade(a)} /></td>
                  <td className="go-acoes">
                    {podeEditar && podeMexer(a.responsavel) && (
                      <button type="button" className="btn small primary" onClick={() => setConcluir(a)}><Check size={13} strokeWidth={1.75} aria-hidden /> Concluir</button>
                    )}
                    <button type="button" className="btn small ghost" onClick={() => setHistorico(a)} title="Histórico de conclusões">
                      <History size={13} strokeWidth={1.75} aria-hidden /> {a.conclusoes}
                    </button>
                    <button type="button" className="btn small ghost" onClick={() => setComentar(a)} title="Comentários">
                      <MessageSquareText size={13} strokeWidth={1.75} aria-hidden />
                    </button>
                    {contexto?.gestor && <BotaoEditar onClick={() => setEditar({ tipo: 'atividade', item: a })} />}
                  </td>
                </tr>
              ))}
              {!lista.length && <Vazio colunas={8} filtrado={filtroAtivo(f)} />}
            </tbody>
          </table>
        </div>
      </div>
      {concluir && <ConcluirModal atividade={concluir} onFechar={() => setConcluir(null)} />}
      {historico && <HistoricoModal atividade={historico} onFechar={() => setHistorico(null)} />}
      {comentar && <ComentariosAtividadeModal atividade={comentar} onFechar={() => setComentar(null)} />}
      {editar && <FormularioModal alvo={editar} onFechar={() => setEditar(null)} />}
    </>
  );
}

// ---------------------------------------------------------------- processos ----
export function ProcessosPage() {
  return (
    <Tela titulo="Processos Tramita" sub="Processos e protocolos por empresa, com o próximo prazo, a situação e as observações do responsável.">
      <Processos />
    </Tela>
  );
}

function Processos() {
  const { registros, contexto, nomeUsuario, nomeEmpresa, podeMexer } = useGestao();
  const podeEditar = usePodeEditar();
  const [params] = useSearchParams();
  const [f, setF] = useState<FiltrosEstado>(() => filtrosDaUrl(params));
  const [atualizar, setAtualizar] = useState<Processo | null>(null);
  const [editar, setEditar] = useState<Alvo | null>(null);
  const lista = useMemo(() => filtrar(registros?.processos ?? [], f, {
    texto: (p) => `${p.numero} ${p.assunto} ${p.obs} ${nomeEmpresa(p.empresa, p.empresaNome)} ${nomeUsuario(p.responsavel)}`,
    empresa: (p) => p.empresa, situacao: (p) => p.situacao, prazo: (p) => p.prazo, responsavel: (p) => p.responsavel,
  }), [registros, f, nomeEmpresa, nomeUsuario]);
  return (
    <>
      <BarraFiltros f={f} setF={setF} situacoes={[...SITUACOES_PROCESSO]} rotuloPrazo="Próximo prazo" />
      <div className="card tight">
        <div className="twrap tall">
          <table className="t">
            <thead><tr><th>Processo / protocolo</th><th>Assunto e observações</th><th>Empresa</th><th>Próximo prazo</th><th>Responsável</th><th>Situação</th><th /></tr></thead>
            <tbody>
              {lista.map((p) => {
                const s = situacaoProcesso(p);
                return (
                  <tr key={p.id}>
                    <td className="mono">{p.numero}</td>
                    <td className="go-titulo">{p.assunto}{p.obs && <div className="hint go-obs">{p.obs}</div>}</td>
                    <td className="go-emp">{nomeEmpresa(p.empresa, p.empresaNome)}</td>
                    <td><Prazo data={p.prazo} fechado={!s.aberto} /></td>
                    <td>{nomeUsuario(p.responsavel)}</td>
                    <td><SituacaoTag s={s} /></td>
                    <td className="go-acoes">
                      {podeEditar && podeMexer(p.responsavel) && (
                        <button type="button" className="btn small primary" onClick={() => setAtualizar(p)}><RefreshCw size={13} strokeWidth={1.75} aria-hidden /> Atualizar</button>
                      )}
                      {contexto?.gestor && <BotaoEditar onClick={() => setEditar({ tipo: 'processo', item: p })} />}
                    </td>
                  </tr>
                );
              })}
              {!lista.length && <Vazio colunas={7} filtrado={filtroAtivo(f)} />}
            </tbody>
          </table>
        </div>
      </div>
      {atualizar && <AcompanharModal alvo={{ tipo: 'processo', item: atualizar }} onFechar={() => setAtualizar(null)} />}
      {editar && <FormularioModal alvo={editar} onFechar={() => setEditar(null)} />}
    </>
  );
}

// ---------------------------------------------------------------- intimações ----
export function IntimacoesPage() {
  return (
    <Tela titulo="Intimações fiscais" sub="Ciência, prazo de resposta e situação de cada intimação, com as observações do responsável.">
      <Intimacoes />
    </Tela>
  );
}

function Intimacoes() {
  const { registros, contexto, nomeUsuario, nomeEmpresa, podeMexer } = useGestao();
  const podeEditar = usePodeEditar();
  const [params] = useSearchParams();
  const [f, setF] = useState<FiltrosEstado>(() => filtrosDaUrl(params));
  const [atualizar, setAtualizar] = useState<Intimacao | null>(null);
  const [editar, setEditar] = useState<Alvo | null>(null);
  const lista = useMemo(() => filtrar(registros?.intimacoes ?? [], f, {
    texto: (i) => `${i.orgao} ${i.numero} ${i.assunto} ${i.obs} ${nomeEmpresa(i.empresa, i.empresaNome)} ${nomeUsuario(i.responsavel)}`,
    empresa: (i) => i.empresa, situacao: (i) => i.situacao, prazo: (i) => i.prazo, responsavel: (i) => i.responsavel,
  }), [registros, f, nomeEmpresa, nomeUsuario]);
  return (
    <>
      <BarraFiltros f={f} setF={setF} situacoes={[...SITUACOES_INTIMACAO]} rotuloPrazo="Prazo de resposta" />
      <div className="card tight">
        <div className="twrap tall">
          <table className="t">
            <thead><tr><th>Intimação</th><th>Assunto e observações</th><th>Empresa</th><th>Ciência</th><th>Prazo de resposta</th><th>Responsável</th><th>Situação</th><th /></tr></thead>
            <tbody>
              {lista.map((i) => {
                const s = situacaoIntimacao(i);
                return (
                  <tr key={i.id}>
                    <td><span className="mono">{i.numero}</span><div className="hint">{i.orgao}</div></td>
                    <td className="go-titulo">{i.assunto}{i.obs && <div className="hint go-obs">{i.obs}</div>}</td>
                    <td className="go-emp">{nomeEmpresa(i.empresa, i.empresaNome)}</td>
                    <td>{dataBr(i.ciencia)}</td>
                    <td><Prazo data={i.prazo} fechado={!s.aberto} /></td>
                    <td>{nomeUsuario(i.responsavel)}</td>
                    <td><SituacaoTag s={s} /></td>
                    <td className="go-acoes">
                      {podeEditar && podeMexer(i.responsavel) && (
                        <button type="button" className="btn small primary" onClick={() => setAtualizar(i)}><RefreshCw size={13} strokeWidth={1.75} aria-hidden /> Atualizar</button>
                      )}
                      {contexto?.gestor && <BotaoEditar onClick={() => setEditar({ tipo: 'intimacao', item: i })} />}
                    </td>
                  </tr>
                );
              })}
              {!lista.length && <Vazio colunas={8} filtrado={filtroAtivo(f)} />}
            </tbody>
          </table>
        </div>
      </div>
      {atualizar && <AcompanharModal alvo={{ tipo: 'intimacao', item: atualizar }} onFechar={() => setAtualizar(null)} />}
      {editar && <FormularioModal alvo={editar} onFechar={() => setEditar(null)} />}
    </>
  );
}
