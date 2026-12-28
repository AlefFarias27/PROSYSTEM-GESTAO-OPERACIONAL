"""Armazenamento de arquivos anexados (Fase 6 — comprovação fiscal): grava bytes em disco sob
`settings.anexos_dir` (volume Docker próprio, fora do código da aplicação e nunca servido como estático —
só por rota autenticada), com hash sha256 (detecta o mesmo arquivo reaproveitado noutra empresa/competência)
e caminho isolado por empresa/competência para nunca colidir. Genérico: reaproveitável por qualquer evidência
de qualquer atividade, não só o MIT.
"""
import hashlib
import os
import uuid

from app.config import settings


def _raiz() -> str:
    raiz = settings.anexos_dir or "/data/anexos"
    os.makedirs(raiz, exist_ok=True)
    return raiz


def _nome_seguro(nome: str) -> str:
    base = os.path.basename(nome or "arquivo")
    seguro = "".join(c if c.isalnum() or c in ".-_" else "_" for c in base)[:150]
    return seguro or "arquivo"


def salvar(conteudo: bytes, *, empresa: str, competencia: str, nome_original: str) -> tuple[str, str]:
    """Grava `conteudo` num caminho único dentro de `empresa/competencia`; devolve (caminho completo
    gravado no banco, hash sha256 do conteúdo)."""
    hash_sha256 = hashlib.sha256(conteudo).hexdigest()
    pasta = os.path.join(_raiz(), empresa or "_", competencia or "_")
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, f"{uuid.uuid4().hex}_{_nome_seguro(nome_original)}")
    with open(caminho, "wb") as arquivo:
        arquivo.write(conteudo)
    return caminho, hash_sha256


def ler(caminho: str) -> bytes:
    with open(caminho, "rb") as arquivo:
        return arquivo.read()


def apagar(caminho: str) -> None:
    try:
        os.remove(caminho)
    except FileNotFoundError:
        pass
