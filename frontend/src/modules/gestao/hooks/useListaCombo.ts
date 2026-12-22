/** Carrega e gerencia uma categoria do cadastro de valores de lista, para alimentar um `ComboBox`
 * (busca + criação inline + inativar/reativar). */
import { useEffect, useState } from 'react';
import type { CategoriaLista, ValorLista } from '../core/tipos';
import { listasApi } from '../services/listasApi';

export function useListaCombo(categoria: CategoriaLista) {
  const [itens, setItens] = useState<ValorLista[]>([]);

  useEffect(() => {
    listasApi.listar(categoria).then(setItens).catch(() => undefined);
  }, [categoria]);

  const criar = async (valor: string): Promise<ValorLista> => {
    const novo = await listasApi.gravar(categoria, null, { valor, ativo: true });
    setItens((xs) => [...xs, novo]);
    return novo;
  };

  const alternarAtivo = async (id: number, ativo: boolean) => {
    const atual = itens.find((x) => x.id === id);
    if (!atual) return;
    const atualizado = await listasApi.gravar(categoria, id, { valor: atual.valor, ativo });
    setItens((xs) => xs.map((x) => (x.id === id ? atualizado : x)));
  };

  return {
    itens,
    criar,
    inativar: (id: number) => alternarAtivo(id, false),
    reativar: (id: number) => alternarAtivo(id, true),
  };
}
