from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ACADEMY_", extra="ignore")

    database_url: str
    secret_key: str
    environment: str = "production"
    cookie_secure: bool = True
    access_minutes: int = 15
    refresh_days: int = 14

    # First account, created only when the users table is empty.
    admin_email: str = ""
    admin_password: str = ""

    content_dir: str = "/content"
    assets_dir: str = "/data/assets"
    max_asset_bytes: int = 5 * 1024 * 1024

    # Empty URL = labs are switched off; the rest of the app still works.
    lab_runner_url: str = ""
    lab_runner_token: str = ""
    lab_ticket_key: str = ""
    lab_ttl_minutes: int = 60

    @field_validator("secret_key")
    @classmethod
    def strong_secret(cls, v: str) -> str:
        if len(v) < 32 or "change-me" in v.lower():
            raise ValueError("ACADEMY_SECRET_KEY must be a random string of 32+ characters")
        return v

    @model_validator(mode="after")
    def lab_secrets(self):
        if self.lab_runner_url and min(len(self.lab_runner_token), len(self.lab_ticket_key)) < 32:
            raise ValueError("Labs are enabled: lab_runner_token and lab_ticket_key need 32+ characters each")
        return self

    @property
    def labs_enabled(self) -> bool:
        return bool(self.lab_runner_url)


@lru_cache
def settings() -> Settings:
    return Settings()
