"""Configuração por ambiente: CORS_ORIGINS."""

import config


def _settings(monkeypatch, **variaveis):
    for nome, valor in variaveis.items():
        monkeypatch.setenv(nome, valor)
    return config.Settings(_env_file=None, database_url="postgresql+psycopg://x@localhost/x", secret_key="x")


def test_cors_padrao_e_o_frontend_local(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    assert _settings(monkeypatch).lista_cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_cors_origins_separadas_por_virgula(monkeypatch):
    s = _settings(monkeypatch, CORS_ORIGINS=" http://localhost:5183/ , http://192.168.0.10:5173,,")
    assert s.lista_cors_origins == ["http://localhost:5183", "http://192.168.0.10:5173"]


def test_api_usa_as_origens_da_configuracao(client):
    origem = config.settings.lista_cors_origins[0]
    resposta = client.options(
        "/login", headers={"Origin": origem, "Access-Control-Request-Method": "POST"}
    )
    assert resposta.headers.get("access-control-allow-origin") == origem
    negada = client.options(
        "/login", headers={"Origin": "http://exemplo.invalido", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in negada.headers

