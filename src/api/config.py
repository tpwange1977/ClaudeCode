from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://devmgmt:devmgmt_secret@localhost:5432/devmgmt"
    redis_url: str = "redis://localhost:6379/0"
    dq_window_hours: int = 1
    celery_beat_interval: int = 60


settings = Settings()
