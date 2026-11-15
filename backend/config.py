from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    database_url: str
    # Banco SÓ dos testes automáticos (pytest), ex.: diagnostico_motores_teste. Só o conftest.py
    # usa esta variável; a API nunca. Ver tests/conftest.py e a seção "Testes" do README.
    database_url_teste: str | None = None
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    # Endereços (origens) do frontend que podem chamar a API, separados por vírgula.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # IA (backend/ml/inferencia.py). Os modelos NÃO vêm com o projeto: sem eles a IA fica
    # indisponível (a API responde 503). Pastas padrão dentro do projeto, ambas no .gitignore;
    # MODELOS_DIR e HF_HOME_IA no .env apontam para outro lugar.
    modelos_dir: Path = BACKEND_DIR / "modelos"
    hf_home_ia: Path = BACKEND_DIR / "modelos" / "hf_cache"
    # Limiares provisórios (ainda sem calibração com casos reais).
    limiar_texto_sim_min: float = 0.15
    limiar_texto: float = 0.6
    limiar_foto: float = 0.5
    max_fotos_ia: int = 8
    # Carrega os modelos de IA em segundo plano ao subir o servidor (variável PRECARREGAR_IA).
    precarregar_ia: bool = False

    # O .env é sempre o de backend/.env (caminho a partir deste arquivo), não importa de qual
    # pasta o comando é executado (raiz do projeto, backend/, botão de rodar do VS Code...).
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env")

    @property
    def lista_cors_origins(self) -> list[str]:
        """CORS_ORIGINS como lista, sem espaços e sem barra no fim."""
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
