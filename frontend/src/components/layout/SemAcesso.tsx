/**
 * Tela no lugar do conteúdo quando a pessoa não tem acesso: cadastro pendente (primeiro
 * acesso), inativo, ou tela fora das permissões dela.
 */
import { ShieldAlert } from 'lucide-react';

import { useAcesso } from '../../context/AcessoContext';

export default function SemAcesso() {
  const { acesso, erro } = useAcesso();
  const situacao = acesso?.situacao;
  let titulo = 'Você não tem acesso a esta tela';
  let texto = 'Peça a liberação ao administrador do sistema na Central de Acesso.';
  if (erro) {
    titulo = 'Não foi possível conferir o seu acesso';
    texto = erro;
  } else if (situacao === 'pendente') {
    titulo = 'Seu acesso ainda não foi liberado';
    texto = 'O seu pedido já aparece para o administrador na Central de Acesso. Assim que ele liberar, recarregue a página.';
  } else if (situacao === 'inativo') {
    titulo = 'Seu acesso está inativo';
    texto = 'Fale com o administrador do sistema para reativá-lo.';
  }
  return (
    <div className="card">
      <div className="empty">
        <ShieldAlert size={28} strokeWidth={1.5} aria-hidden />
        <h2>{titulo}</h2>
        <p>{texto}</p>
        {acesso && <p className="hint">Login: <b>{acesso.username}</b>{acesso.perfil ? ` · perfil ${acesso.perfil}` : ''}</p>}
      </div>
    </div>
  );
}
