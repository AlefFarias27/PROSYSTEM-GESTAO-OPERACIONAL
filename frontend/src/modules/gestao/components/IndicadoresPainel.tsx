/**
 * Indicadores do Planejamento de Atividades (Fase 5), na própria Visão Geral — sem tela nova. Tudo calculado
 * sobre o prazo interno (o legal é só informativo e não aparece aqui); denominador zero mostra «—», nunca 0%
 * (0% é um resultado real — nenhuma base de cálculo é outra coisa).
 */
import { useEffect, useState } from 'react';
import { useGestao } from '../GestaoContext';
import { indicadoresApi, mensagemErro } from '../services/catalogoApi';
import type { Indicadores } from '../core/tiposPlanejamento';

function mesAtual(): string {
  return new Date().toISOString().slice(0, 7);
}

function Taxa({ valor }: { valor: number | null }) {
  if (valor === null) return <>—</>;
  return <>{valor}%</>;
}

export default function IndicadoresPainel() {
  const { escopo, nomeUsuario, nomeEmpresa } = useGestao();
  const [mesExecucao, setMesExecucao] = useState(mesAtual());
  const [ind, setInd] = useState<Indicadores | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    let vivo = true;
    indicadoresApi.obter(mesExecucao, escopo)
      .then((r) => { if (vivo) { setInd(r); setErro(null); } })
      .catch((e) => { if (vivo) { setErro(mensagemErro(e)); setInd(null); } });
    return () => { vivo = false; };
  }, [mesExecucao, escopo]);

  return (
    <div className="card tight section-gap">
      <div className="card-h">
        <div>
          <h2>Indicadores do Planejamento de Atividades</h2>
          <div className="sub">Pontualidade, execução e atraso — sempre pelo prazo interno; o prazo legal é só informativo.</div>
        </div>
        <div className="field narrow">
          <label htmlFor="ind-mes">Mês de execução</label>
          <input id="ind-mes" className="input" type="month" value={mesExecucao} onChange={(e) => setMesExecucao(e.target.value)} />
        </div>
      </div>
      {erro && <div className="notice err">{erro}</div>}
      {ind && (
        <>
          <div className="kpis go-kpis">
            <div className="kpi">
              <div className="k-l">Ocorrências no mês</div>
              <div className="k-v">{ind.totalOcorrencias}</div>
              <div className="k-s">{ind.concluidas} concluídas</div>
            </div>
            <div className="kpi">
              <div className="k-l">Taxa de execução</div>
              <div className="k-v"><Taxa valor={ind.taxaExecucao} /></div>
              <div className="k-s">concluídas do total elegível</div>
            </div>
            <div className="kpi">
              <div className="k-l">Taxa de pontualidade</div>
              <div className={`k-v${ind.taxaPontualidade !== null && ind.taxaPontualidade < 70 ? ' neg' : ''}`}><Taxa valor={ind.taxaPontualidade} /></div>
              <div className="k-s">concluídas dentro do prazo interno</div>
            </div>
            <div className="kpi">
              <div className="k-l">Taxa de atraso aberto</div>
              <div className={`k-v${ind.taxaAtrasoAberto ? ' neg' : ''}`}><Taxa valor={ind.taxaAtrasoAberto} /></div>
              <div className="k-s">{ind.abertasVencidas} de {ind.abertasVencidas + ind.abertasNoPrazo} em aberto</div>
            </div>
          </div>

          <div className="go-duas section-gap">
            <div className="twrap">
              <table className="t">
                <thead><tr><th>Responsável</th><th className="num">Total</th><th className="num">Concluídas no prazo</th>
                  <th className="num">Concluídas em atraso</th><th className="num">Abertas vencidas</th></tr></thead>
                <tbody>
                  {ind.porResponsavel.map((r) => (
                    <tr key={r.responsavel}>
                      <td>{nomeUsuario(r.responsavel)}</td>
                      <td className="num">{r.total}</td>
                      <td className="num">{r.concluidasNoPrazo}</td>
                      <td className={`num${r.concluidasEmAtraso ? ' cell-neg' : ''}`}>{r.concluidasEmAtraso}</td>
                      <td className={`num${r.abertasVencidas ? ' cell-neg' : ''}`}>{r.abertasVencidas}</td>
                    </tr>
                  ))}
                  {!ind.porResponsavel.length && <tr><td className="empty-cell" colSpan={5}>Nenhuma ocorrência neste mês.</td></tr>}
                </tbody>
              </table>
            </div>
            {ind.reincidencia.length > 0 && (
              <div className="twrap">
                <table className="t">
                  <thead><tr><th>Reincidência de atraso</th><th>Empresa</th><th className="num">Ocorrências em atraso</th></tr></thead>
                  <tbody>
                    {ind.reincidencia.map((r) => (
                      <tr key={`${r.empresa}-${r.modeloId}`}>
                        <td className="go-titulo">{r.modeloNome}</td>
                        <td className="go-emp">{nomeEmpresa(r.empresa, r.empresaNome)}</td>
                        <td className="num cell-neg">{r.ocorrenciasEmAtraso}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
