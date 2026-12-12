from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    AGENT_MEMORY_ENABLED: bool = False
    AGENT_CONTEXT_ENABLED: bool = True
    AGENT_MODEL_CALL_LIMIT: int = Field(10, ge=1, le=30)
    MEMORY_EMBED_CACHE: Path = Path(".cache/kelma")
    MEMORY_MIN_SCORE: float = Field(0.37, ge=0, le=1)
    APP_ENV: Literal["production","hackathon","test"] = "production"
    PICTOGRAM_STORAGE: Literal["local","supabase"] = "supabase"
    ALLOW_DEMO_SYMBOLS: bool = False
    GROQ_API_KEY: SecretStr = SecretStr("")
    LLM_PROVIDER: Literal["groq", "freellmapi", "hybrid"] = "groq"
    FREELLMAPI_ENABLED: bool = True
    FREELLMAPI_BASE_URL: str = "http://localhost:3001/v1"
    FREELLMAPI_API_KEY: SecretStr = SecretStr("")
    FREELLMAPI_MODEL: str = "auto"
    FREELLMAPI_REGISTRY: Path = Path("gateway-registry.json")
    FREELLMAPI_NODE_MODELS: dict[str, str] = Field(default_factory=dict)
    LLM_NODE_MODELS: dict[str, str] = Field(default_factory=dict)
    LLM_FALLBACK_ENABLED: bool = True
    LLM_DYNAMIC_ROUTING_ENABLED: bool = False
    LLM_MAX_CONCURRENT_REQUESTS: int = Field(2, ge=1, le=32)
    LLM_MODEL: str = "openai/gpt-oss-120b"
    LLM_FAST_MODEL: str = "openai/gpt-oss-20b"
    LLM_TEMPERATURE: float = 0.2
    LLM_TIMEOUT: float = Field(60, gt=0)
    LLM_MAX_RETRIES: int = Field(2, ge=0, le=5)
    AGENT_MAX_ITERATIONS: int = Field(10, ge=1, le=30)
    AGENT_MAX_REPAIR_ATTEMPTS: int = Field(2, ge=0, le=5)
    LANGSMITH_API_KEY: SecretStr = SecretStr("")
    LANGSMITH_PROJECT: str = "kelma"
    LANGSMITH_ENDPOINT: str = ""
    LANGSMITH_WORKSPACE_ID: str = ""
    LANGSMITH_TRACING: bool = True
    # OpenTelemetry export to Grafana LGTM (backend/Grafana/docker-compose.yml).
    OTEL_ENABLED: bool = True
    OTEL_SERVICE_NAME: str = "kelma-api"
    OTEL_EXPORTER_OTLP_ENDPOINT: str = "http://localhost:4318"
    OTEL_TRACES_SAMPLER_ARG: float = 1.0
    TTS_PROVIDER: Literal["azure"] = "azure"
    AZURE_SPEECH_KEY: SecretStr = SecretStr("")
    AZURE_SPEECH_REGION: str = Field("", pattern="^[a-z0-9-]*$")
    TTS_LANGUAGE: Literal["ar-TN"] = "ar-TN"
    TTS_VOICE: str = "ar-TN-ReemNeural"
    TTS_ALTERNATIVE_VOICE: str = "ar-TN-HediNeural"
    TTS_OUTPUT_FORMAT: Literal["audio-24khz-48kbitrate-mono-mp3"] = (
        "audio-24khz-48kbitrate-mono-mp3"
    )
    TTS_TIMEOUT: float = Field(30, gt=0)
    TTS_CACHE_ENABLED: bool = True
    MEDIA_ROOT: Path = Path("./media")
    # On-demand pictograms: Cloudflare Workers AI called directly (not through FreeLLMAPI).
    CLOUDFLARE_ACCOUNT_ID: str = ""
    CLOUDFLARE_API_TOKEN: SecretStr = SecretStr("")
    IMAGE_GENERATION_ENABLED: bool = True
    IMAGE_MODEL: Literal["@cf/black-forest-labs/flux-1-schnell"] = "@cf/black-forest-labs/flux-1-schnell"
    IMAGE_LIMIT: int = Field(4, ge=0, le=8)  # per batch
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Clerk
    NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY: SecretStr
    CLERK_SECRET_KEY: SecretStr
    # Optional PEM public key (Dashboard → API keys → JWT public key) for networkless
    # session-token verification. Without it the Clerk SDK fetches the JWKS with the secret key.
    CLERK_JWT_KEY: SecretStr | None = None
    # Origins allowed to have issued the session token (the `azp` claim). JSON list in .env.
    CLERK_AUTHORIZED_PARTIES: list[str] = ["http://localhost:3000"]

    # Browser origins allowed to call the API (the Next.js app). JSON list in .env.
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    # Postgres
    POSTGRES_HOST: SecretStr
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: SecretStr
    POSTGRES_PASSWORD: SecretStr
    POSTGRES_DB: SecretStr
    # asyncpg ssl mode: disable | prefer | require | verify-ca | verify-full.
    # "prefer" works for both local Postgres and Supabase.
    POSTGRES_SSLMODE: str = "prefer"

    # Supabase
    SUPABASE_URL: str
    SUPABASE_PUBLISHABLE_KEY: str
    SUPABASE_SECRET_KEY: str
    SUPABASE_JWKS_URL: str

    @property
    def database_url(self) -> URL:
        """Async SQLAlchemy URL. Built with URL.create so special characters in the password are safe."""
        return URL.create(
            "postgresql+asyncpg",
            username=self.POSTGRES_USER.get_secret_value(),
            password=self.POSTGRES_PASSWORD.get_secret_value(),
            host=self.POSTGRES_HOST.get_secret_value(),
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB.get_secret_value(),
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
