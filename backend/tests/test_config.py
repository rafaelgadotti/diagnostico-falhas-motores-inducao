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


def test_modelos_padrao_ficam_dentro_do_projeto(monkeypatch):
    monkeypatch.delenv("MODELOS_DIR", raising=False)
    monkeypatch.delenv("HF_HOME_IA", raising=False)
    s = _settings(monkeypatch)
    assert s.modelos_dir == config.BACKEND_DIR / "modelos_publicos"
    assert s.modelos_dir.is_absolute()
    assert {"texto_tfidf.joblib", "foto_clip.joblib", "metadata.json"} <= {p.name for p in s.modelos_dir.iterdir()}
    assert s.hf_home_ia == config.BACKEND_DIR / "modelos" / "hf_cache"


def test_modelos_podem_apontar_para_outra_pasta(monkeypatch, tmp_path):
    s = _settings(monkeypatch, MODELOS_DIR=str(tmp_path / "m"), HF_HOME_IA=str(tmp_path / "h"))
    assert (s.modelos_dir, s.hf_home_ia) == (tmp_path / "m", tmp_path / "h")
