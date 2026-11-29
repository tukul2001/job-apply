import os

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(case_sensitive=True)
    PROJECT_NAME: str = "AI Career Agent"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"

    # Database
    DATABASE_URL: str = "sqlite:///./sql_app.db"

    # Security
    SECRET_KEY: str = "secret-key-change-this-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8  # 8 days

    # Files
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_MB: int = 15

    # --- AI providers (all optional; unset means NOT CONFIGURED) ---
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-latest"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = ""
    OPENAI_COMPAT_BASE_URL: str = ""
    OPENAI_COMPAT_API_KEY: str = ""
    OPENAI_COMPAT_MODEL: str = ""
    CUSTOM_LLM_BASE_URL: str = ""
    CUSTOM_LLM_API_KEY: str = ""
    CUSTOM_LLM_MODEL: str = ""



def _env(key: str, default: str = "") -> str:
    """Read optional credentials from the environment; never required."""
    return os.environ.get(key, default)


# Default origins for local development (frontend dev server + common host).
# Override in production with the CORS_ORIGINS env var (comma-separated).
_DEFAULT_CORS_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://10.0.0.94:5173",  # LAN IP for Windows access
    "http://100.88.147.4:5173",  # Tailscale IP
]


def cors_origins() -> list[str]:
    """CORS origins: comma-separated CORS_ORIGINS env var, or dev defaults.

    Read at call time so tests and runtime config changes are honored.
    """
    raw = os.environ.get("CORS_ORIGINS", "")
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or list(_DEFAULT_CORS_ORIGINS)


settings = Settings()
# Merge environment overrides for optional provider keys (env wins over defaults).
settings.OPENAI_API_KEY = _env("OPENAI_API_KEY", settings.OPENAI_API_KEY)
settings.ANTHROPIC_API_KEY = _env("ANTHROPIC_API_KEY", settings.ANTHROPIC_API_KEY)
settings.GEMINI_API_KEY = _env("GEMINI_API_KEY", settings.GEMINI_API_KEY)
settings.OLLAMA_BASE_URL = _env("OLLAMA_BASE_URL", settings.OLLAMA_BASE_URL)
settings.OLLAMA_MODEL = _env("OLLAMA_MODEL", settings.OLLAMA_MODEL)
settings.OPENAI_COMPAT_BASE_URL = _env("OPENAI_COMPAT_BASE_URL", settings.OPENAI_COMPAT_BASE_URL)
settings.OPENAI_COMPAT_API_KEY = _env("OPENAI_COMPAT_API_KEY", settings.OPENAI_COMPAT_API_KEY)
settings.OPENAI_COMPAT_MODEL = _env("OPENAI_COMPAT_MODEL", settings.OPENAI_COMPAT_MODEL)
settings.CUSTOM_LLM_BASE_URL = _env("CUSTOM_LLM_BASE_URL", settings.CUSTOM_LLM_BASE_URL)
settings.CUSTOM_LLM_API_KEY = _env("CUSTOM_LLM_API_KEY", settings.CUSTOM_LLM_API_KEY)
settings.CUSTOM_LLM_MODEL = _env("CUSTOM_LLM_MODEL", settings.CUSTOM_LLM_MODEL)
