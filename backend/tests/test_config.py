from app.core.config import settings


def test_relational_database_is_sql_server():
    assert str(settings.sqlalchemy_database_uri).startswith("mssql+pyodbc://")
    assert "postgres" not in str(settings.sqlalchemy_database_uri).lower()
