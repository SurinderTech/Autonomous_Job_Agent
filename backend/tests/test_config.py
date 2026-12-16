import pytest


def test_settings_normalizes_database_url_and_cors(monkeypatch: pytest.MonkeyPatch):
    from app.core.config import Settings

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@db.example.com:5432/jobs")
    monkeypatch.setenv("FRONTEND_URL", "https://jobs.example.com/")
    monkeypatch.setenv("CORS_ORIGINS", "https://admin.example.com/, https://jobs.example.com")

    settings = Settings(_env_file=None)
    assert settings.DATABASE_URL == "postgresql+asyncpg://user:pass@db.example.com:5432/jobs"
    assert settings.effective_cors_origins == [
        "https://admin.example.com",
        "https://jobs.example.com",
    ]
    assert settings.effective_cors_origin_regex is None


def test_prepare_async_database_url_for_neon():
    from app.db.session import prepare_async_database_url

    url, connect_args = prepare_async_database_url(
        "postgresql+asyncpg://user:pass@ep-cool-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    )
    assert url == "postgresql+asyncpg://user:pass@ep-cool-pooler.us-east-2.aws.neon.tech/neondb"
    assert connect_args == {"ssl": "require", "statement_cache_size": 0}

