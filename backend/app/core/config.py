"""PRAGYA FastAPI Backend — Core Configuration"""
import os
from pydantic_settings import BaseSettings


def _parse_cors_origins() -> list[str]:
    """Parse CORS_ORIGINS env var (comma-separated) or return defaults."""
    raw = os.environ.get("CORS_ORIGINS", "")
    if raw:
        return [o.strip() for o in raw.split(",") if o.strip()]
    return ["http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:3000"]


class Settings(BaseSettings):
    postgres_url: str = "postgresql://pragya:pragya_secret@localhost:5432/pragya"
    prometheus_url: str = "http://localhost:9090"
    ollama_url: str = "http://localhost:11434"
    chromadb_url: str = "http://localhost:8001"
    ollama_model: str = "phi3:mini"
    embedding_model: str = "nomic-embed-text"
    risk_threshold: float = 0.65

    # Store CORS as a plain string — we parse it ourselves to avoid pydantic-settings
    # v2's JSON parsing requirement for List fields in env vars.
    cors_origins_raw: str = ""

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @property
    def cors_origins(self) -> list[str]:
        return _parse_cors_origins()


settings = Settings()
