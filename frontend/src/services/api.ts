import axios from 'axios';

// Cliente HTTP da aplicação.
// - baseURL relativa ('') => chama a MESMA origem; o Nginx faz proxy de /api ao backend.
//   Assim some a dependência de IP fixo no build e o CORS.
// - withCredentials: true => envia/recebe o cookie httpOnly de sessão (SSO).
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? '',
  withCredentials: true,
});

// Sem sessão o backend responde 401; o AuthContext/ProtectedRoute cuidam do redirect ao SSO.
export default api;

/** Mensagem legível de qualquer erro (axios, Error, string). */
export function mensagemErro(e: unknown): string {
  if (axios.isAxiosError(e)) {
    const dados = e.response?.data as { error?: unknown; detail?: unknown } | undefined;
    if (dados && typeof dados.error === 'string' && dados.error) return dados.error;
    if (dados && typeof dados.detail === 'string' && dados.detail) return dados.detail;
    if (e.response) {
      if (e.response.status === 401) return 'Sessão expirada. Entre novamente.';
      return `Erro ${e.response.status} na API.`;
    }
    return 'Sem resposta do servidor.';
  }
  if (e instanceof Error) return e.message || 'Erro inesperado.';
  return String(e ?? 'Erro inesperado.');
}
