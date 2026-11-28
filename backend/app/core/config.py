from pathlib import Path
from typing import Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Application
    APP_NAME: str = "DevPilot AI"
    APP_ENV: str = Field(default="development")
    SECRET_KEY: str = Field(min_length=32)
    ENCRYPTION_KEY: str = Field(min_length=32)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Primary Relational Database: Microsoft SQL Server 2022 ONLY
    MSSQL_SA_PASSWORD: str = Field(min_length=8)
    MSSQL_DATABASE: str = Field(default="DevPilotDB")
    MSSQL_HOST: str = Field(default="localhost")
    MSSQL_PORT: int = Field(default=1433)
    MSSQL_DRIVER: str = Field(default="ODBC Driver 18 for SQL Server")
    MSSQL_TRUST_SERVER_CERTIFICATE: bool = False
    DATABASE_URL: Optional[str] = None

    # Redis & Celery
    REDIS_URL: str = Field(default="redis://localhost:6379/0")
    CELERY_BROKER_URL: str = Field(default="redis://localhost:6379/1")
    CELERY_RESULT_BACKEND: str = Field(default="redis://localhost:6379/2")

    # Qdrant Vector DB
    QDRANT_URL: str = Field(default="http://localhost:6333")
    QDRANT_API_KEY: Optional[str] = None
    QDRANT_COLLECTION: str = "devpilot_codebase"

    # AI & LLM Provider
    OPENAI_API_KEY: Optional[str] = None
    LLM_MODEL: str = Field(default="gpt-4o")
    LLM_FALLBACK_PROVIDER: str = Field(default="smart_mock")

    # GitHub Integration
    GITHUB_CLIENT_ID: Optional[str] = None
    GITHUB_CLIENT_SECRET: Optional[str] = None
    GITHUB_APP_ID: Optional[str] = None
    GITHUB_PRIVATE_KEY: Optional[str] = None

    # Host & Endpoints
    FRONTEND_URL: str = Field(default="http://localhost:5173")
    BACKEND_URL: str = Field(default="http://localhost:8000")

    # Resource & Budget Limits
    MAX_AGENT_ITERATIONS: int = Field(default=15)
    MAX_TASK_DURATION_SECONDS: int = Field(default=600)
    MAX_INPUT_TOKENS: int = Field(default=128000)
    MAX_OUTPUT_TOKENS: int = Field(default=8192)
    MAX_REPOSITORY_SIZE_MB: int = Field(default=100)
    REPOSITORY_STORAGE_PATH: str = Field(default="/data/devpilot-repositories")

    # Sandboxed Code Execution
    SANDBOX_MEMORY_LIMIT: str = Field(default="512m")
    SANDBOX_CPU_LIMIT: str = Field(default="1.0")
    SANDBOX_TIMEOUT_SECONDS: int = Field(default=120)

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.APP_ENV.lower() != "production":
            return self

        for name in ("SECRET_KEY", "ENCRYPTION_KEY", "MSSQL_SA_PASSWORD"):
            value = getattr(self, name)
            if len(value.strip()) < 32 or value.upper().startswith("CHANGE_ME"):
                raise ValueError(f"{name} must be replaced with a strong production secret")
        for name in ("FRONTEND_URL", "BACKEND_URL"):
            value = getattr(self, name).rstrip("/")
            if not value.startswith("https://"):
                raise ValueError(f"{name} must use HTTPS in production")
        return self

    @field_validator("DATABASE_URL")
    @classmethod
    def only_sql_server(cls, value: Optional[str]) -> Optional[str]:
        if value and not value.lower().startswith("mssql+pyodbc://"):
            raise ValueError("DATABASE_URL must use the Microsoft SQL Server mssql+pyodbc dialect")
        return value

    @property
    def sqlalchemy_database_uri(self) -> URL | str:
        """Build a properly escaped SQL Server ODBC URL (Driver 18)."""
        if self.DATABASE_URL and self.DATABASE_URL.strip():
            return self.DATABASE_URL
        trust_cert = "yes" if self.APP_ENV != "production" or self.MSSQL_TRUST_SERVER_CERTIFICATE else "no"
        odbc = (
            f"DRIVER={{{self.MSSQL_DRIVER}}};SERVER={self.MSSQL_HOST},{self.MSSQL_PORT};"
            f"DATABASE={self.MSSQL_DATABASE};UID=sa;PWD={self.MSSQL_SA_PASSWORD};"
            f"Encrypt=yes;TrustServerCertificate={trust_cert};"
        )
        return URL.create("mssql+pyodbc", query={"odbc_connect": odbc})

    @property
    def master_database_uri(self) -> str:
        """Connection URI to master db for checking and creating DevPilotDB."""
        trust_cert = "yes" if self.APP_ENV != "production" or self.MSSQL_TRUST_SERVER_CERTIFICATE else "no"
        odbc = (
            f"DRIVER={{{self.MSSQL_DRIVER}}};SERVER={self.MSSQL_HOST},{self.MSSQL_PORT};"
            f"DATABASE=master;UID=sa;PWD={self.MSSQL_SA_PASSWORD};"
            f"Encrypt=yes;TrustServerCertificate={trust_cert};"
        )
        return URL.create("mssql+pyodbc", query={"odbc_connect": odbc})


settings = Settings()
