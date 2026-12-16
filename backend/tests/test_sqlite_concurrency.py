"""PERF-04 tests: SQLite WAL mode, busy timeout and connection behaviour."""
from __future__ import annotations

import multiprocessing
import os
import queue
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import NullPool

from backend.app import config
from backend.app.database.engine import (
    SQLiteInitializationError,
    create_database_engine,
    initialize_database,
    is_memory_sqlite_url,
    is_sqlite_url,
    sqlite_connect_args,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
TEST_SECRET = "perf04-test-secret-key-with-enough-entropy"


def _run_python(
    code: str, env_overrides: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    """Run a short script against this checkout with isolated configuration."""
    env = os.environ.copy()
    for name in ("DEBUG", "SECRET_KEY", "DATABASE_URL", "SQLITE_BUSY_TIMEOUT_MS"):
        env.pop(name, None)
    env.update({"DEBUG": "true", "SECRET_KEY": TEST_SECRET})
    env.update(env_overrides)
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def _create_file_engine(
    tmp_path: Path, busy_timeout_ms: int, *, name: str = "probe.db", **engine_kwargs
):
    """Create a production-configured engine and run the WAL initialization step."""
    engine = create_database_engine(
        f"sqlite:///{(tmp_path / name).as_posix()}",
        busy_timeout_ms=busy_timeout_ms,
        **engine_kwargs,
    )
    initialize_database(engine)
    return engine


def _create_delete_mode_engine(tmp_path: Path, name: str):
    """Create a file-backed engine without converting it to WAL yet."""
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    engine = create_database_engine(url, busy_timeout_ms=5000)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE probe (id INTEGER PRIMARY KEY, value TEXT)"
        )
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "delete"
    return engine, url


def _initialize_in_process(
    db_path: str, start_event, result_queue
) -> None:
    """Top-level multiprocessing worker: initialize one shared fresh database."""
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    from backend.app.database.engine import (  # noqa: PLC0415
        create_database_engine,
        initialize_database,
    )

    engine = None
    try:
        engine = create_database_engine(
            f"sqlite:///{Path(db_path).as_posix()}",
            busy_timeout_ms=5000,
        )
        start_event.wait(30)
        initialize_database(engine, timeout_ms=30_000)
        with engine.connect() as connection:
            journal = connection.exec_driver_sql("PRAGMA journal_mode").scalar()
        result_queue.put(("ok", journal))
    except BaseException as exc:  # noqa: BLE001 - report failures to the parent
        result_queue.put(("error", f"{type(exc).__name__}: {exc}"))
    finally:
        if engine is not None:
            engine.dispose()


def _pragma(engine, statement: str):
    with engine.connect() as connection:
        return connection.exec_driver_sql(statement).scalar()


# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
def test_busy_timeout_defaults_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SQLITE_BUSY_TIMEOUT_MS", raising=False)
    assert config.parse_int_env("SQLITE_BUSY_TIMEOUT_MS", "5000", minimum=0) == 5000


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("0", 0), ("2500", 2500), (" 750 ", 750), ("+125", 125)],
)
def test_busy_timeout_accepts_integers(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: int
) -> None:
    monkeypatch.setenv("SQLITE_BUSY_TIMEOUT_MS", raw)
    assert config.parse_int_env("SQLITE_BUSY_TIMEOUT_MS", "5000", minimum=0) == expected


@pytest.mark.parametrize("raw", ["", "   ", "abc", "1.5", "-1", "10ms"])
def test_busy_timeout_rejects_invalid_values(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv("SQLITE_BUSY_TIMEOUT_MS", raw)
    with pytest.raises(config.ConfigurationError):
        config.parse_int_env("SQLITE_BUSY_TIMEOUT_MS", "5000", minimum=0)


def test_settings_expose_configured_busy_timeout() -> None:
    result = _run_python(
        "from backend.app.config import settings\nprint(settings.SQLITE_BUSY_TIMEOUT_MS)",
        {"SQLITE_BUSY_TIMEOUT_MS": "3210"},
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "3210"


def test_invalid_busy_timeout_fails_configuration_import() -> None:
    result = _run_python(
        "import backend.app.config",
        {"SQLITE_BUSY_TIMEOUT_MS": "not-a-number"},
    )
    assert result.returncode != 0
    assert "SQLITE_BUSY_TIMEOUT_MS" in result.stderr


# --------------------------------------------------------------------------- #
# Engine and connection behaviour
# --------------------------------------------------------------------------- #
def test_file_engine_enables_wal_and_configured_busy_timeout(tmp_path: Path) -> None:
    engine = _create_file_engine(tmp_path, 1234)
    try:
        assert _pragma(engine, "PRAGMA journal_mode") == "wal"
        assert _pragma(engine, "PRAGMA busy_timeout") == 1234
    finally:
        engine.dispose()


def test_new_connections_receive_pragmas_with_null_pool(tmp_path: Path) -> None:
    engine = _create_file_engine(tmp_path, 4321, name="fresh.db", poolclass=NullPool)
    try:
        for _ in range(3):
            assert _pragma(engine, "PRAGMA journal_mode") == "wal"
            assert _pragma(engine, "PRAGMA busy_timeout") == 4321
    finally:
        engine.dispose()


def test_in_memory_engine_sets_timeout_without_wal() -> None:
    engine = create_database_engine("sqlite:///:memory:", busy_timeout_ms=777)
    try:
        initialize_database(engine)
        assert _pragma(engine, "PRAGMA journal_mode") == "memory"
        assert _pragma(engine, "PRAGMA busy_timeout") == 777
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "url",
    [
        "sqlite://",
        "sqlite:///:memory:",
        "sqlite+pysqlite:///:memory:",
        "sqlite:///file:perf04_mem?mode=memory&cache=shared&uri=true",
        "sqlite:///file::memory:?cache=shared&uri=true",
    ],
)
def test_memory_databases_do_not_attempt_wal(url: str) -> None:
    engine = create_database_engine(url, busy_timeout_ms=777)
    try:
        initialize_database(engine)
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() != "wal"
            assert connection.exec_driver_sql("PRAGMA busy_timeout").scalar() == 777
    finally:
        engine.dispose()


def test_uri_memory_detection_requires_uri_true() -> None:
    assert (
        is_memory_sqlite_url("sqlite:///file:memdb1?mode=memory&uri=true") is True
    )
    assert is_memory_sqlite_url("sqlite:///file:memdb1?mode=memory") is False
    assert (
        is_memory_sqlite_url("sqlite:///file::memory:?cache=shared&uri=true") is True
    )
    assert is_memory_sqlite_url("sqlite:///file::memory:?cache=shared") is False
    assert is_memory_sqlite_url("sqlite:///file:memdb1?uri=true") is False


def test_non_sqlite_urls_are_not_modified() -> None:
    postgres_url = "postgresql+psycopg://user:pass@localhost:5432/anvaya"
    assert is_sqlite_url("sqlite:///probe.db") is True
    assert is_sqlite_url("sqlite+pysqlite:///probe.db") is True
    assert is_sqlite_url(postgres_url) is False
    assert is_memory_sqlite_url("sqlite:///:memory:") is True
    assert is_memory_sqlite_url("sqlite:///probe.db") is False
    assert sqlite_connect_args(postgres_url, 5000) == {}


def test_application_engine_uses_configured_sqlite_settings(tmp_path: Path) -> None:
    db_path = tmp_path / "application.db"
    code = (
        "from backend.app.database.engine import initialize_database\n"
        "from backend.app.database.session import engine\n"
        "initialize_database(engine)\n"
        "with engine.connect() as connection:\n"
        "    print(connection.exec_driver_sql('PRAGMA journal_mode').scalar())\n"
        "    print(connection.exec_driver_sql('PRAGMA busy_timeout').scalar())\n"
        "engine.dispose()\n"
    )
    result = _run_python(
        code,
        {
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "SQLITE_BUSY_TIMEOUT_MS": "2468",
        },
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["wal", "2468"]


# --------------------------------------------------------------------------- #
# Concurrent access and lock contention
# --------------------------------------------------------------------------- #
def test_concurrent_writer_waits_for_lock_release(tmp_path: Path) -> None:
    engine = _create_file_engine(tmp_path, 5000)
    lock_connection = None
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)"
            )

        lock_connection = engine.connect()
        lock_connection.exec_driver_sql("BEGIN IMMEDIATE")
        lock_connection.exec_driver_sql("INSERT INTO probe (value) VALUES ('first')")

        started = threading.Event()
        finished = threading.Event()
        errors: list[BaseException] = []

        def writer() -> None:
            started.set()
            try:
                with engine.connect() as connection:
                    connection.exec_driver_sql("BEGIN IMMEDIATE")
                    connection.exec_driver_sql(
                        "INSERT INTO probe (value) VALUES ('second')"
                    )
                    connection.commit()
            except BaseException as exc:  # pragma: no cover - failure diagnostics
                errors.append(exc)
            finally:
                finished.set()

        thread = threading.Thread(target=writer, daemon=True)
        thread.start()
        assert started.wait(5)
        time.sleep(0.4)
        lock_connection.commit()
        lock_connection.close()
        lock_connection = None
        assert finished.wait(10), "concurrent writer did not finish"
        thread.join(5)
        assert not thread.is_alive()
        assert errors == []

        with engine.connect() as connection:
            rows = connection.exec_driver_sql(
                "SELECT value FROM probe ORDER BY id"
            ).all()
        assert [row[0] for row in rows] == ["first", "second"]
    finally:
        if lock_connection is not None:
            lock_connection.rollback()
            lock_connection.close()
        engine.dispose()


def test_lock_contention_times_out_after_busy_timeout(tmp_path: Path) -> None:
    engine = _create_file_engine(tmp_path, 200)
    lock_connection = None
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)"
            )

        lock_connection = engine.connect()
        lock_connection.exec_driver_sql("BEGIN IMMEDIATE")
        lock_connection.exec_driver_sql("INSERT INTO probe (value) VALUES ('held')")

        started = time.monotonic()
        with pytest.raises(OperationalError, match="database is locked"):
            with engine.connect() as connection:
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                connection.exec_driver_sql(
                    "INSERT INTO probe (value) VALUES ('blocked')"
                )
                connection.commit()
        elapsed = time.monotonic() - started

        assert elapsed >= 0.1
        assert elapsed < 5.0
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT COUNT(*) FROM probe").scalar() == 0
    finally:
        if lock_connection is not None:
            lock_connection.rollback()
            lock_connection.close()
        engine.dispose()


def test_zero_busy_timeout_fails_immediately_on_write_contention(
    tmp_path: Path,
) -> None:
    engine = _create_file_engine(tmp_path, 0, name="zero_timeout.db")
    lock_connection = None
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)"
            )

        lock_connection = engine.connect()
        lock_connection.exec_driver_sql("BEGIN IMMEDIATE")
        lock_connection.exec_driver_sql("INSERT INTO probe (value) VALUES ('held')")

        started = time.monotonic()
        with pytest.raises(OperationalError, match="database is locked"):
            with engine.connect() as connection:
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                connection.exec_driver_sql(
                    "INSERT INTO probe (value) VALUES ('blocked')"
                )
                connection.commit()
        elapsed = time.monotonic() - started

        assert elapsed < 1.0
    finally:
        if lock_connection is not None:
            lock_connection.rollback()
            lock_connection.close()
        engine.dispose()


# --------------------------------------------------------------------------- #
# First-time WAL initialization
# --------------------------------------------------------------------------- #
def test_concurrent_first_initialization_threads(tmp_path: Path) -> None:
    db_path = tmp_path / "threads.db"
    url = f"sqlite:///{db_path.as_posix()}"
    engines = [
        create_database_engine(url, busy_timeout_ms=5000) for _ in range(8)
    ]
    barrier = threading.Barrier(len(engines))
    errors: list[BaseException] = []
    errors_lock = threading.Lock()

    def worker(engine) -> None:
        try:
            barrier.wait(timeout=20)
            initialize_database(engine, timeout_ms=30_000)
        except BaseException as exc:  # pragma: no cover - failure diagnostics
            with errors_lock:
                errors.append(exc)

    threads = [
        threading.Thread(target=worker, args=(engine,), daemon=True)
        for engine in engines
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)

    try:
        assert all(not thread.is_alive() for thread in threads)
        assert errors == []
        with engines[0].connect() as connection:
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
    finally:
        for engine in engines:
            engine.dispose()


def test_multiprocess_first_initialization(tmp_path: Path) -> None:
    context = multiprocessing.get_context("spawn")
    db_path = tmp_path / "multiprocess.db"
    start_event = context.Event()
    result_queue = context.Queue()
    processes = [
        context.Process(
            target=_initialize_in_process,
            args=(str(db_path), start_event, result_queue),
        )
        for _ in range(4)
    ]
    for process in processes:
        process.start()
    start_event.set()

    results = []
    try:
        for _ in processes:
            results.append(result_queue.get(timeout=90))
    except queue.Empty:
        pytest.fail("Timed out waiting for multiprocess WAL initialization")
    finally:
        for process in processes:
            process.join(timeout=30)
            if process.is_alive():
                process.terminate()
                process.join(5)

    assert len(results) == len(processes), results
    assert all(status == "ok" for status, _ in results), results
    assert all(journal == "wal" for _, journal in results), results

    connection = sqlite3.connect(db_path)
    try:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    finally:
        connection.close()


def test_initialization_waits_for_active_reader(tmp_path: Path) -> None:
    holder_engine, url = _create_delete_mode_engine(tmp_path, "active_reader.db")
    init_engine = create_database_engine(url, busy_timeout_ms=5000)
    reader = holder_engine.connect()
    reader.exec_driver_sql("BEGIN")
    reader.exec_driver_sql("SELECT * FROM probe").all()

    started = threading.Event()
    outcome: dict[str, str] = {}

    def run_initialization() -> None:
        started.set()
        try:
            initialize_database(init_engine, timeout_ms=10_000)
            outcome["result"] = "ok"
        except BaseException as exc:  # pragma: no cover - failure diagnostics
            outcome["result"] = f"{type(exc).__name__}: {exc}"

    thread = threading.Thread(target=run_initialization, daemon=True)
    thread.start()
    assert started.wait(5)
    time.sleep(0.5)
    reader.rollback()
    reader.close()
    thread.join(15)

    try:
        assert not thread.is_alive()
        assert outcome.get("result") == "ok", outcome
        with init_engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
    finally:
        holder_engine.dispose()
        init_engine.dispose()


def test_initialization_waits_for_active_writer(tmp_path: Path) -> None:
    holder_engine, url = _create_delete_mode_engine(tmp_path, "active_writer.db")
    init_engine = create_database_engine(url, busy_timeout_ms=5000)
    writer = holder_engine.connect()
    writer.exec_driver_sql("BEGIN IMMEDIATE")
    writer.exec_driver_sql("INSERT INTO probe (value) VALUES ('held')")

    started = threading.Event()
    outcome: dict[str, str] = {}

    def run_initialization() -> None:
        started.set()
        try:
            initialize_database(init_engine, timeout_ms=10_000)
            outcome["result"] = "ok"
        except BaseException as exc:  # pragma: no cover - failure diagnostics
            outcome["result"] = f"{type(exc).__name__}: {exc}"

    thread = threading.Thread(target=run_initialization, daemon=True)
    thread.start()
    assert started.wait(5)
    time.sleep(0.5)
    writer.rollback()
    writer.close()
    thread.join(15)

    try:
        assert not thread.is_alive()
        assert outcome.get("result") == "ok", outcome
        with init_engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
    finally:
        holder_engine.dispose()
        init_engine.dispose()


def test_initialization_fails_clearly_when_reader_never_releases(
    tmp_path: Path,
) -> None:
    holder_engine, url = _create_delete_mode_engine(tmp_path, "blocked_reader.db")
    init_engine = create_database_engine(url, busy_timeout_ms=5000)
    reader = holder_engine.connect()
    reader.exec_driver_sql("BEGIN")
    reader.exec_driver_sql("SELECT * FROM probe").all()

    try:
        with pytest.raises(SQLiteInitializationError, match="WAL"):
            initialize_database(init_engine, timeout_ms=300)
    finally:
        reader.rollback()
        reader.close()

    try:
        initialize_database(init_engine, timeout_ms=5000)
        with init_engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
    finally:
        holder_engine.dispose()
        init_engine.dispose()


# --------------------------------------------------------------------------- #
# Alembic uses the same configuration
# --------------------------------------------------------------------------- #
def test_alembic_engine_enables_wal(tmp_path: Path) -> None:
    db_path = tmp_path / "migrated.db"
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "DEBUG": "true",
            "SECRET_KEY": TEST_SECRET,
            "SQLITE_BUSY_TIMEOUT_MS": "2500",
        }
    )
    # Apply the baseline revision only: this exercises Alembic's online engine
    # without depending on the rest of the pre-existing migration chain.
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "0001_baseline"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"

    connection = sqlite3.connect(db_path)
    try:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert (
            connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            == "0001_baseline"
        )
    finally:
        connection.close()
