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
