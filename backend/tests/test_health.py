"""Teste mínimo de fumaça: /health é público e responde 200."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_ok():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_api_protegida_sem_sessao_401():
    r = client.get("/api/auth/me")
    assert r.status_code == 401
    assert r.json()["success"] is False
