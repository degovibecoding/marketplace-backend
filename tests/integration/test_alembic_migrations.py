"""Integration tests for Alembic migrations."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import clear_settings_cache

from tests.conftest import DEFAULT_ENV


def _run_alembic(
    *args: str,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-m", "alembic"] + list(args)
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    return subprocess.run(
        cmd,
        cwd=cwd or os.getcwd(),
        env=full_env,
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.fixture
def alembic_env_sqlite(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """Env for migration tests: temp SQLite DB and full app config."""
    db_path = tmp_path / "migrations_test.db"
    url = f"sqlite:///{db_path}"
    env = {**DEFAULT_ENV, "DATABASE__URL": url}
    clear_settings_cache()
    yield db_path, env
    clear_settings_cache()


def test_migrations_apply_on_empty_db(alembic_env_sqlite: tuple[Path, dict[str, str]], monkeypatch: pytest.MonkeyPatch) -> None:
    db_path, env = alembic_env_sqlite
    root = Path(__file__).resolve().parent.parent.parent
    monkeypatch.chdir(root)
    result = _run_alembic("upgrade", "head", cwd=root, env=env)
    assert result.returncode == 0, (result.stdout, result.stderr)

    import sqlite3
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [row[0] for row in cur.fetchall()]
    finally:
        conn.close()

    assert "alembic_version" in tables
    assert "products" in tables
    assert "product_attributes" in tables
    assert "sellers" in tables
    assert "offers" in tables


def test_migrations_downgrade_then_upgrade(alembic_env_sqlite: tuple[Path, dict[str, str]], monkeypatch: pytest.MonkeyPatch) -> None:
    db_path, env = alembic_env_sqlite
    root = Path(__file__).resolve().parent.parent.parent
    monkeypatch.chdir(root)
    up = _run_alembic("upgrade", "head", cwd=root, env=env)
    assert up.returncode == 0, (up.stdout, up.stderr)

    down = _run_alembic("downgrade", "base", cwd=root, env=env)
    assert down.returncode == 0, (down.stdout, down.stderr)

    import sqlite3
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables_after_down = [row[0] for row in cur.fetchall()]
    finally:
        conn.close()

    assert "products" not in tables_after_down
    assert "sellers" not in tables_after_down
    assert "offers" not in tables_after_down

    up2 = _run_alembic("upgrade", "head", cwd=root, env=env)
    assert up2.returncode == 0, (up2.stdout, up2.stderr)

    conn2 = sqlite3.connect(str(db_path))
    try:
        cur2 = conn2.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables_after_up2 = [row[0] for row in cur2.fetchall()]
    finally:
        conn2.close()

    assert "products" in tables_after_up2
    assert "sellers" in tables_after_up2
    assert "offers" in tables_after_up2
