/**
 * Editor da regra de vencimento (dia fixo, Nº dia útil, dia da semana, offset de dias, derivado do legal).
 * `valor === null` é «não informado nesta camada» (herda) — só aparece quando `permiteHerdar`. Marcar
 * explicitamente «sem prazo legal» é uma regra do tipo `nenhum`, diferente de herdar.
 */
import { DIAS_SEMANA, regraPadrao, type AjusteDiaNaoUtil, type RegraVencimento } from '../core/tiposPlanejamento';

interface Props {
  valor: RegraVencimento | null;
  onChange: (v: RegraVencimento | null) => void;
  permiteHerdar?: boolean;
  permiteNenhum?: boolean;
  idPrefixo: string;
}

const ROTULO_TIPO: Record<RegraVencimento['tipo'], string> = {
  dia_fixo_mes: 'Dia fixo do mês', dia_util_mes: 'Nº dia útil do mês', dia_semana_ocorrencia: 'Dia da semana',
  offset_dias: 'N dias antes/depois de uma referência', derivado_do_legal: 'Igual ao prazo legal (ou N dias antes)', nenhum: 'Sem prazo legal',
};

function ajusteSelect(id: string, valor: AjusteDiaNaoUtil, onChange: (v: AjusteDiaNaoUtil) => void) {
  return (
    <div className="field narrow">
      <label htmlFor={id}>Se cair em dia não útil</label>
      <select id={id} className="select" value={valor} onChange={(e) => onChange(e.target.value as AjusteDiaNaoUtil)}>
        <option value="manter">Manter a data</option>
        <option value="antecipar">Antecipar</option>
        <option value="postergar">Postergar</option>
      </select>
    </div>
  );
}

export default function EditorRegraVencimento({ valor, onChange, permiteHerdar, permiteNenhum, idPrefixo }: Props) {
  const tiposDisponiveis: RegraVencimento['tipo'][] = [
    'dia_fixo_mes', 'dia_util_mes', 'dia_semana_ocorrencia', 'offset_dias',
    ...(permiteNenhum ? (['derivado_do_legal', 'nenhum'] as const) : (['derivado_do_legal'] as const)),
  ];
  const tipoAtual = valor?.tipo ?? (permiteHerdar ? '' : tiposDisponiveis[0]);

  const mudarTipo = (tipo: string) => {
    if (tipo === '') { onChange(null); return; }
    onChange(regraPadrao(tipo as RegraVencimento['tipo']));
  };

  return (
    <div className="go-regra">
      <div className="field narrow">
        <label htmlFor={`${idPrefixo}-tipo`}>Tipo de regra</label>
        <select id={`${idPrefixo}-tipo`} className="select" value={tipoAtual} onChange={(e) => mudarTipo(e.target.value)}>
          {permiteHerdar && <option value="">(herdar da camada de cima)</option>}
          {tiposDisponiveis.map((t) => <option key={t} value={t}>{ROTULO_TIPO[t]}</option>)}
        </select>
      </div>

      {valor?.tipo === 'dia_fixo_mes' && (
        <>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-dia`}>Dia do mês</label>
            <input id={`${idPrefixo}-dia`} className="input" type="number" min={1} max={31} value={valor.dia}
              onChange={(e) => onChange({ ...valor, dia: Number(e.target.value) || 1 })} />
          </div>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-inexistente`}>Se o dia não existir no mês</label>
            <select id={`${idPrefixo}-inexistente`} className="select" value={valor.diaInexistente}
              onChange={(e) => onChange({ ...valor, diaInexistente: e.target.value as 'ultimo_dia_mes' | 'bloquear' })}>
              <option value="ultimo_dia_mes">Usar o último dia do mês</option>
              <option value="bloquear">Bloquear para revisão</option>
            </select>
          </div>
          {ajusteSelect(`${idPrefixo}-ajuste`, valor.ajuste, (v) => onChange({ ...valor, ajuste: v }))}
        </>
      )}

      {valor?.tipo === 'dia_util_mes' && (
        <>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-n`}>Nº do dia útil</label>
            <input id={`${idPrefixo}-n`} className="input" type="number" min={1} max={23} value={valor.n}
              onChange={(e) => onChange({ ...valor, n: Number(e.target.value) || 1 })} />
          </div>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-aPartirDo`}>Contado a partir do</label>
            <select id={`${idPrefixo}-aPartirDo`} className="select" value={valor.aPartirDo}
              onChange={(e) => onChange({ ...valor, aPartirDo: e.target.value as 'inicio' | 'fim' })}>
              <option value="inicio">Início do mês (1º, 2º…)</option>
              <option value="fim">Fim do mês (último, penúltimo…)</option>
            </select>
          </div>
        </>
      )}

      {valor?.tipo === 'dia_semana_ocorrencia' && (
        <>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-diaSemana`}>Dia da semana</label>
            <select id={`${idPrefixo}-diaSemana`} className="select" value={valor.diaSemana}
              onChange={(e) => onChange({ ...valor, diaSemana: Number(e.target.value) })}>
              {DIAS_SEMANA.map((d, i) => <option key={d} value={i}>{d}</option>)}
            </select>
          </div>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-ocorrencia`}>Ocorrência no mês</label>
            <select id={`${idPrefixo}-ocorrencia`} className="select" value={valor.ocorrencia}
              onChange={(e) => onChange({ ...valor, ocorrencia: Number(e.target.value) })}>
              <option value={1}>1ª</option><option value={2}>2ª</option><option value={3}>3ª</option>
              <option value={4}>4ª</option><option value={-1}>Última</option>
            </select>
          </div>
          {ajusteSelect(`${idPrefixo}-ajuste`, valor.ajuste, (v) => onChange({ ...valor, ajuste: v }))}
        </>
      )}

      {valor?.tipo === 'offset_dias' && (
        <>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-qtd`}>Quantidade de dias</label>
            <input id={`${idPrefixo}-qtd`} className="input" type="number" min={0} value={valor.quantidade}
              onChange={(e) => onChange({ ...valor, quantidade: Math.max(0, Number(e.target.value) || 0) })} />
          </div>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-unidade`}>Em dias</label>
            <select id={`${idPrefixo}-unidade`} className="select" value={valor.unidade}
              onChange={(e) => onChange({ ...valor, unidade: e.target.value as 'corridos' | 'uteis' })}>
              <option value="corridos">Corridos</option><option value="uteis">Úteis</option>
            </select>
          </div>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-direcao`}>Direção</label>
            <select id={`${idPrefixo}-direcao`} className="select" value={valor.direcao}
              onChange={(e) => onChange({ ...valor, direcao: e.target.value as 'antes' | 'depois' })}>
              <option value="antes">Antes</option><option value="depois">Depois</option>
            </select>
          </div>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-referencia`}>Referência</label>
            <select id={`${idPrefixo}-referencia`} className="select" value={valor.referencia}
              onChange={(e) => onChange({ ...valor, referencia: e.target.value as 'inicio_competencia' | 'fim_competencia' })}>
              <option value="inicio_competencia">Início da competência</option>
              <option value="fim_competencia">Fim da competência</option>
            </select>
          </div>
          {valor.unidade === 'corridos' && ajusteSelect(`${idPrefixo}-ajuste`, valor.ajuste, (v) => onChange({ ...valor, ajuste: v }))}
        </>
      )}

      {valor?.tipo === 'derivado_do_legal' && (
        <>
          <div className="field narrow">
            <label htmlFor={`${idPrefixo}-qtd`}>Dias antes do prazo legal (0 = igual)</label>
            <input id={`${idPrefixo}-qtd`} className="input" type="number" min={0} value={valor.quantidade}
              onChange={(e) => onChange({ ...valor, quantidade: Math.max(0, Number(e.target.value) || 0) })} />
          </div>
          {valor.quantidade > 0 && (
            <div className="field narrow">
              <label htmlFor={`${idPrefixo}-unidade`}>Em dias</label>
              <select id={`${idPrefixo}-unidade`} className="select" value={valor.unidade}
                onChange={(e) => onChange({ ...valor, unidade: e.target.value as 'corridos' | 'uteis' })}>
                <option value="corridos">Corridos</option><option value="uteis">Úteis</option>
              </select>
            </div>
          )}
        </>
      )}
    </div>
  );
}
