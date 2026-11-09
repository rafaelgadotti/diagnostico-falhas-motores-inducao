from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    # Banco SÓ dos testes automáticos (pytest), ex.: diagnostico_motores_teste. Só o conftest.py
    # usa esta variável; a API nunca. Ver tests/conftest.py e a seção "Testes" do README.
    database_url_teste: str | None = None
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    # IA (backend/ml/inferencia.py). Sobrescrevíveis por variável de ambiente com o mesmo nome.
    modelos_dir: Path = Path(r"D:\diagnostico-motores-dados\modelos_v2")
    hf_home_ia: Path = Path(r"D:\diagnostico-motores-dados\cache_modelos")
    # Limiares provisórios (ainda sem calibração com casos reais).
    limiar_texto_sim_min: float = 0.15
    limiar_texto: float = 0.6
    limiar_foto: float = 0.5
    max_fotos_ia: int = 8
    # Carrega os modelos de IA em segundo plano ao subir o servidor (variável PRECARREGAR_IA).
    precarregar_ia: bool = False

    # O .env é sempre o de backend/.env (caminho a partir deste arquivo), não importa de qual
    # pasta o comando é executado (raiz do projeto, backend/, botão de rodar do VS Code...).
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parent / ".env")


settings = Settings()
