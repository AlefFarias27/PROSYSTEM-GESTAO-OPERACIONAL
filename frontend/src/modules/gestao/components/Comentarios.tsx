/**
 * Lista de comentários de um registro (conta do balancete, atividade ou ocorrência) — sempre em ordem
 * cronológica, nunca aninhada: uma resposta mostra "respondendo a fulano" acima do texto. Editar é só de quem
 * escreveu; excluir é de quem escreveu ou do gestor (`podeEditar`/`podeExcluir` já vêm calculados do backend).
 */
import { useState } from 'react';
import { CornerDownRight, Pencil, Send, Trash2, X } from 'lucide-react';
import { useToast } from '../../../components/ui';
import { useGestao } from '../GestaoContext';
import type { Comentario } from '../core/tipos';
import { mensagemErro } from '../services/gestaoApi';

const quandoFoi = (iso: string) => new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });

interface ComentariosProps {
  comentarios: Comentario[] | null;
  erro: string;
  podeComentar: boolean;
  onCriar: (texto: string, respostaA: number | null) => Promise<boolean>;
  onEditar: (id: number, texto: string) => Promise<boolean>;
  onExcluir: (id: number) => Promise<boolean>;
}

export default function Comentarios({ comentarios, erro, podeComentar, onCriar, onEditar, onExcluir }: ComentariosProps) {
  const { nomeUsuario } = useGestao();
  const { toast } = useToast();
  const [texto, setTexto] = useState('');
  const [respostaA, setRespostaA] = useState<number | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [editando, setEditando] = useState<number | null>(null);
  const [textoEdicao, setTextoEdicao] = useState('');
  const [mexendo, setMexendo] = useState<number | null>(null);

  const porId = new Map((comentarios ?? []).map((c) => [c.id, c]));

  const enviar = async () => {
    if (!texto.trim()) return;
    setEnviando(true);
    try {
      if (await onCriar(texto.trim(), respostaA)) { setTexto(''); setRespostaA(null); }
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setEnviando(false);
    }
  };

  const salvarEdicao = async (id: number) => {
    if (!textoEdicao.trim()) return;
    setMexendo(id);
    try {
      if (await onEditar(id, textoEdicao.trim())) setEditando(null);
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setMexendo(null);
    }
  };

  const excluir = async (id: number) => {
    if (!window.confirm('Excluir este comentário?')) return;
    setMexendo(id);
    try {
      await onExcluir(id);
    } catch (e) {
      toast(mensagemErro(e), 'err');
    } finally {
      setMexendo(null);
    }
  };

  return (
    <div className="go-comentarios">
      {erro && <div className="notice err">{erro}</div>}
      {!comentarios && !erro && <div className="hint">Carregando comentários…</div>}
      {comentarios && !comentarios.length && <div className="hint">Nenhum comentário ainda.</div>}
      {comentarios && !!comentarios.length && (
        <div className="go-comentarios-lista">
          {comentarios.map((c) => {
            const alvo = c.respostaA != null ? porId.get(c.respostaA) : undefined;
            return (
              <div key={c.id} className="go-comentario">
                {alvo && (
                  <div className="hint go-comentario-resposta">
                    <CornerDownRight size={11} strokeWidth={1.75} aria-hidden /> respondendo a {nomeUsuario(alvo.autor)}
                  </div>
                )}
                <div className="go-comentario-cab">
                  <strong>{nomeUsuario(c.autor)}</strong>
                  <span className="hint">{quandoFoi(c.criadoEm)}{c.editadoEm ? ' · editado' : ''}</span>
                </div>
                {editando === c.id ? (
                  <div className="go-comentario-editar">
                    <textarea className="input" rows={2} maxLength={4000} value={textoEdicao} onChange={(e) => setTextoEdicao(e.target.value)} />
                    <div className="go-comentario-acoes">
                      <button type="button" className="btn small" onClick={() => setEditando(null)}>Cancelar</button>
                      <button type="button" className="btn small primary" disabled={mexendo === c.id} onClick={() => { void salvarEdicao(c.id); }}>
                        Salvar
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="go-comentario-texto">{c.texto}</div>
                    {podeComentar && (
                      <div className="go-comentario-acoes">
                        <button type="button" className="btn small ghost" onClick={() => setRespostaA(c.id)}>Responder</button>
                        {c.podeEditar && (
                          <button type="button" className="btn small ghost" onClick={() => { setEditando(c.id); setTextoEdicao(c.texto); }}>
                            <Pencil size={11} strokeWidth={1.75} aria-hidden /> Editar
                          </button>
                        )}
                        {c.podeExcluir && (
                          <button type="button" className="btn small ghost" disabled={mexendo === c.id} onClick={() => { void excluir(c.id); }}>
                            <Trash2 size={11} strokeWidth={1.75} aria-hidden /> Excluir
                          </button>
                        )}
                      </div>
                    )}
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
      {podeComentar && (
        <div className="go-comentario-novo">
          {respostaA != null && (
            <div className="hint go-comentario-resposta">
              respondendo a {nomeUsuario(porId.get(respostaA)?.autor ?? '')}
              <button type="button" className="btn small ghost" onClick={() => setRespostaA(null)}><X size={11} strokeWidth={1.75} aria-hidden /> cancelar</button>
            </div>
          )}
          <textarea id="go-comentario-novo" className="input" rows={2} maxLength={4000} value={texto}
            placeholder="escreva um comentário…" onChange={(e) => setTexto(e.target.value)} />
          <button type="button" className="btn small primary" disabled={enviando || !texto.trim()} onClick={() => { void enviar(); }}>
            <Send size={13} strokeWidth={1.75} aria-hidden /> {enviando ? 'Enviando…' : 'Comentar'}
          </button>
        </div>
      )}
    </div>
  );
}
