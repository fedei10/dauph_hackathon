from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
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
