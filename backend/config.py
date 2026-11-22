from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    database_url: str
    database_url_teste: str | None = None
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    modelos_dir: Path = BACKEND_DIR / "modelos_publicos"
    hf_home_ia: Path = BACKEND_DIR / "modelos" / "hf_cache"
    limiar_texto_sim_min: float = 0.15
    limiar_texto: float = 0.6
    limiar_foto: float = 0.5
    max_fotos_ia: int = 8
    precarregar_ia: bool = False

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env")

    @property
    def lista_cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
