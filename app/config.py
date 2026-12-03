from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # everything comes from env vars (.env locally, Secret Manager on GKE)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "local"
    debug: bool = False
    # SecretStr -> masked in logs and error output
    database_url: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    # read env once, not on every request
    return Settings()
