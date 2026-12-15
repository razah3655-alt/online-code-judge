"""All settings come from environment variables. Compose loads .env.example and then .env."""
from functools import lru_cache

from pydantic_settings import BaseSettings

DEMO_PREFIX = "demo-only-"


class Settings(BaseSettings):
    app_env: str = "development"
    log_level: str = "INFO"
    app_base_url: str = "http://localhost:8000"
    cookie_secure: bool = False
    session_hours: int = 12

    postgres_host: str = "db"
    postgres_db: str = "judge"
    postgres_user: str = "judge"
    postgres_password: str = ""
    redis_url: str = "redis://redis:6379/0"

    admin_email: str = ""
    admin_password: str = ""
    demo_password: str = ""

    login_max_failures: int = 5
    login_lock_minutes: int = 15

    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_tls: bool = False
    mail_from: str = "Online Judge <no-reply@example.com>"

    judge_concurrency: int = 4
    ai_concurrency: int = 2

    runner_url: str = "http://runner:9000"
    runner_token: str = ""

    llm_provider: str = "mock"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_timeout_seconds: float = 45
    ai_judge_prompt_version: str = "v4"
    ai_testcase_prompt_version: str = "v1"

    prompts_dir: str = "/srv/prompts"
    frontend_dir: str = "/srv/frontend"

    @property
    def database_url(self) -> str:
        from sqlalchemy import URL

        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)

    def check_production(self) -> None:
        """Public demo passwords must never protect a real installation."""
        if self.app_env != "production":
            return
        for name in ("postgres_password", "runner_token"):
            value = getattr(self, name)
            if not value or value.startswith(DEMO_PREFIX):
                raise SystemExit(f"{name.upper()} must be set to a private value when APP_ENV=production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
