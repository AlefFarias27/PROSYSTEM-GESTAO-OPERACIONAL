/**
 * Matriz de permissões: cada tela com Sem acesso · Visualizar · Editar, agrupada como no menu.
 * O cabeçalho de cada grupo aplica o mesmo nível a todas as telas dele.
 */
import { porGrupo, type Nivel, type Permissoes, type Tela } from '../core/tipos';

type Opcao = Nivel | '';
const OPCOES: [Opcao, string][] = [['', 'Sem acesso'], ['ver', 'Visualizar'], ['editar', 'Editar']];

interface Props {
  telas: Tela[];
  valor: Permissoes;
  onChange?: (p: Permissoes) => void;
  /** Telas que não podem mudar (ex.: a Central de Acesso no perfil Administrador). */
  travadas?: string[];
}

export default function MatrizPermissoes({ telas, valor, onChange, travadas = [] }: Props) {
  const somenteLeitura = !onChange;
  const definir = (ids: string[], n: Opcao) => {
    if (!onChange) return;
    const novo = { ...valor };
    ids.filter((id) => !travadas.includes(id)).forEach((id) => { if (n) novo[id] = n; else delete novo[id]; });
    onChange(novo);
  };

  return (
    <div className="twrap ac-matriz-wrap">
      <table className="t ac-matriz">
        <thead><tr><th className="first">Tela</th><th>Permissão</th></tr></thead>
        <tbody>
          {porGrupo(telas).map(([grupo, lista]) => (
            <GrupoLinhas key={grupo} grupo={grupo} telas={lista} valor={valor} definir={definir}
              somenteLeitura={somenteLeitura} travadas={travadas} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface GrupoProps {
  grupo: string;
  telas: Tela[];
  valor: Permissoes;
  definir: (ids: string[], n: Opcao) => void;
  somenteLeitura: boolean;
  travadas: string[];
}

function GrupoLinhas({ grupo, telas, valor, definir, somenteLeitura, travadas }: GrupoProps) {
  const ids = telas.map((t) => t.id);
  return (
    <>
      <tr className="dark1">
        <td className="first">{grupo}</td>
        <td>
          {!somenteLeitura && (
            <div className="ac-grupo-acoes">
              {OPCOES.map(([n, r]) => (
                <button key={n || 'nada'} type="button" className="btn small ghost" onClick={() => definir(ids, n)}>
                  Todas: {r.toLowerCase()}
                </button>
              ))}
            </div>
          )}
        </td>
      </tr>
      {telas.map((t) => {
        const atual: Opcao = valor[t.id] ?? '';
        const travada = travadas.includes(t.id);
        return (
          <tr key={t.id}>
            <td className="first">{t.nome}</td>
            <td>
              <div className="seg" role="radiogroup" aria-label={`Permissão em ${t.nome}`}>
                {OPCOES.map(([n, r]) => (
                  <button key={n || 'nada'} type="button" role="radio" aria-checked={atual === n}
                    className={`${atual === n ? 'on' : ''} ac-nivel-${n || 'nada'}`}
                    disabled={somenteLeitura || travada} onClick={() => definir([t.id], n)}>{r}</button>
                ))}
              </div>
            </td>
          </tr>
        );
      })}
    </>
  );
}
