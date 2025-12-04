from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"  # Ignore extra fields from .env
    )
    
    database_url: str = "postgresql://autopilot:autopilot@db:5432/autopilot"
    env: Optional[str] = "local"  # Optional environment field


settings = Settings()