from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment then .env files."""

    model_config = SettingsConfigDict(
        # Later files override earlier ones: backend/.env wins over repo-root .env.
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Core
    APP_ENV: str = "development"
    API_BASE_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:3000"
    SECRET_KEY: str = "dev-only-secret-change-me-0123456789abcdef"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Data services
    DATABASE_URL: str = "postgresql+psycopg://threatlens:threatlens@localhost:5432/threatlens"
    REDIS_URL: str = "redis://localhost:6379/0"
    OPENSEARCH_URL: str = "http://localhost:9200"
    OS_INDEX_INDICATORS: str = "threatlens-indicators"

    # Threat-intel providers (empty = provider disabled / mock data)
    OTX_API_KEY: str = ""
    ABUSEIPDB_API_KEY: str = ""
    VIRUSTOTAL_API_KEY: str = ""
    GREYNOISE_API_KEY: str = ""
    SHODAN_API_KEY: str = ""
    ABUSECH_AUTH_KEY: str = ""

    # Scoring
    SEVERITY_ALERT_THRESHOLD: float = 80.0
    DEFAULT_IOC_TTL_DAYS: int = 90

    # Ops
    RUN_MIGRATIONS: bool = False
    LOG_LEVEL: str = "INFO"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
