from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Clerk
    NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY: SecretStr
    CLERK_SECRET_KEY: SecretStr

    # Postgres
    POSTGRES_HOST: SecretStr
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: SecretStr
    POSTGRES_PASSWORD: SecretStr
    POSTGRES_DB: SecretStr

    # Supabase
    SUPABASE_URL: str
    SUPABASE_PUBLISHABLE_KEY: str
    SUPABASE_SECRET_KEY: str
    SUPABASE_JWKS_URL: str


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
