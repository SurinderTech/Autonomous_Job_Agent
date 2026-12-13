"""Self-hosted database management CLI (status, init, backup) for SQLite and PostgreSQL."""

import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
from urllib.parse import urlparse

from sqlalchemy import func, select, text

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import AsyncSessionLocal, engine
import app.models  # noqa: F401
from app.main import seed_default_sources


def _sqlite_path_from_url(database_url: str) -> Path:
    prefix = "sqlite+aiosqlite:///"
    raw_path = database_url[len(prefix) :] if database_url.startswith(prefix) else database_url
    return Path(raw_path).resolve()


async def cmd_init() -> None:
    """Create schema tables if missing and seed default job sources."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        await seed_default_sources(db)
    print(f"Database initialized ({engine.dialect.name}).")


async def cmd_status() -> None:
    """Verify database connectivity and print table row counts."""
    async with AsyncSessionLocal() as db:
        await db.execute(text("SELECT 1"))
        print(f"Database status: OK (dialect={engine.dialect.name})")
        for table in Base.metadata.sorted_tables:
            count = await db.scalar(select(func.count()).select_from(table))
            print(f"  - {table.name}: {count}")


async def _export_json_backup(output_path: Path) -> None:
    """Export all tables to a portable JSON snapshot."""
    payload: dict[str, list[dict[str, object]]] = {}
    async with AsyncSessionLocal() as db:
        for table in Base.metadata.sorted_tables:
            rows = (await db.execute(select(table))).mappings().all()
            payload[table.name] = [
                {
                    k: (v.isoformat() if isinstance(v, datetime) else v)
                    for k, v in row.items()
                }
                for row in rows
            ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _backup_sqlite(database_url: str, output_path: Path) -> None:
    src_path = _sqlite_path_from_url(database_url)
    if not src_path.exists():
        raise FileNotFoundError(f"SQLite database not found at {src_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(src_path) as src_conn, sqlite3.connect(output_path) as dst_conn:
        src_conn.backup(dst_conn)


def _backup_postgres(database_url: str, output_path: Path) -> bool:
    pg_dump = shutil.which("pg_dump")
    if not pg_dump:
        return False
    parsed = urlparse(database_url.replace("postgresql+asyncpg://", "postgresql://"))
    sync_url = parsed.geturl()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [pg_dump, "--no-owner", "--no-privileges", "-f", str(output_path), sync_url],
        check=True,
    )
    return True


async def cmd_backup(output: str | None) -> None:
    """Create a consistent backup snapshot in backend/backups/ or the requested path."""
    settings = get_settings()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    backup_dir = Path("backups")

    if settings.DATABASE_URL.startswith("sqlite"):
        dest = Path(output) if output else backup_dir / f"autonomous_job_agent-{stamp}.db"
        _backup_sqlite(settings.DATABASE_URL, dest)
        print(f"SQLite backup written to {dest.resolve()}")
        return

    sql_dest = Path(output) if output else backup_dir / f"autonomous_job_agent-{stamp}.sql"
    if _backup_postgres(settings.DATABASE_URL, sql_dest):
        print(f"PostgreSQL dump written to {sql_dest.resolve()}")
        return

    json_dest = Path(output) if output else backup_dir / f"autonomous_job_agent-{stamp}.json"
    await _export_json_backup(json_dest)
    print(f"pg_dump not found; JSON backup written to {json_dest.resolve()}")


async def _dispatch(args: argparse.Namespace) -> None:
    try:
        if args.command == "init":
            await cmd_init()
        elif args.command == "status":
            await cmd_status()
        elif args.command == "backup":
            await cmd_backup(args.output)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Autonomous_Job_Agent self-hosted database manager")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Create tables and seed default job sources")
    sub.add_parser("status", help="Check connectivity and show table row counts")
    backup_parser = sub.add_parser("backup", help="Create a database backup snapshot")
    backup_parser.add_argument("--output", help="Optional output file path")

    args = parser.parse_args()
    asyncio.run(_dispatch(args))


if __name__ == "__main__":
    main()
