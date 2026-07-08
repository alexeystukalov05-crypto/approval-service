from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite+aiosqlite:///./approval.db"
    service_name: str = "approval-service"
    debug: bool = False

    class Config:
        env_file = ".env"


settings = Settings()
