"""Create the configured application database on a fresh local SQL Server instance."""
from sqlalchemy import create_engine, text

from app.core.config import settings


def ensure_database_exists() -> None:
    engine = create_engine(settings.master_database_uri, pool_pre_ping=True)
    database_name = settings.MSSQL_DATABASE.replace("]", "]]" )
    database_literal = settings.MSSQL_DATABASE.replace("'", "''")
    try:
        with engine.connect() as connection:
            connection.execution_options(isolation_level="AUTOCOMMIT").execute(
                text(f"IF DB_ID(N'{database_literal}') IS NULL CREATE DATABASE [{database_name}]")
            )
    finally:
        engine.dispose()


if __name__ == "__main__":
    ensure_database_exists()
