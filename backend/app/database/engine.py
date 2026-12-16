"""
SQLAlchemy Engine Construction with SQLite Concurrency Settings

SQLite permits only one writer at a time. WAL journal mode lets readers continue
while a writer holds the write lock, and ``busy_timeout`` makes a competing writer
wait for that lock instead of failing immediately with ``database is locked``.

WAL activation is a database-level initialization step, not a per-connection
operation: changing the journal mode requires exclusive access and can fail with
``SQLITE_BUSY`` while other connections are active. ``initialize_database``
serializes that transition across threads and processes, rechecks the current
mode, and retries bounded lock contention. The ``connect`` listener only applies
the per-connection busy timeout. In-memory databases are left in their native
journal mode because SQLite does not support WAL for them.
"""
from __future__ import annotations

import errno
import hashlib
import logging
import os
import sqlite3
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, Engine, make_url

logger = logging.getLogger(__name__)

# WAL conversion may need to wait for an existing reader or writer to finish.
# This is deliberately longer than the default busy timeout because it covers
# first-time initialization, not ordinary request-level lock contention.
WAL_INIT_TIMEOUT_MS = 30_000
_LOCK_POLL_SECONDS = 0.05

_THREAD_LOCKS: dict[str, threading.Lock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()


class SQLiteInitializationError(RuntimeError):
    """Raised when SQLite WAL initialization cannot be completed safely."""


def is_sqlite_url(url: str | URL) -> bool:
    """Return True when ``url`` targets SQLite (including its pysqlite dialect)."""
    return make_url(url).get_backend_name() == "sqlite"


def _uri_parameters_enabled(parsed: URL) -> bool:
    """Return True when SQLite URI query parameters are enabled for ``parsed``."""
    return str(parsed.query.get("uri", "")).strip().lower() in {
        "true",
        "1",
        "yes",
        "on",
    }


def is_memory_sqlite_url(url: str | URL) -> bool:
    """Return True for in-memory SQLite URLs, which cannot use WAL mode.

    URI query parameters (such as ``mode=memory``) are only honoured when the URL
    also contains ``uri=true``. Without that flag SQLAlchemy ignores the query
    arguments and opens a literal file path, so the database must be treated as
    file-backed.
    """
    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite":
        return False

    database = parsed.database or ""
    if database in {"", ":memory:"}:
        return True
    if not _uri_parameters_enabled(parsed):
        return False
    if str(parsed.query.get("mode", "")).lower() == "memory":
        return True
    return database.startswith("file::memory:")


def sqlite_connect_args(url: str | URL, busy_timeout_ms: int) -> dict[str, Any]:
    """Return DBAPI connect arguments for a SQLite URL, or none for other backends."""
    if not is_sqlite_url(url):
        return {}
    return {
        # FastAPI request handlers may touch one connection from different threads.
        "check_same_thread": False,
        # Keep the driver-level wait aligned with the PRAGMA applied on connect.
        "timeout": busy_timeout_ms / 1000.0,
    }


def configure_sqlite_engine(engine: Engine, *, busy_timeout_ms: int) -> None:
    """Apply the per-connection SQLite busy timeout.

    WAL activation is intentionally not performed here. Changing the journal
    mode requires exclusive access and must be serialized by
    :func:`initialize_database` during database initialization instead.
    """
    if engine.dialect.name != "sqlite":
        return

    @event.listens_for(engine, "connect")
    def _apply_sqlite_busy_timeout(
        dbapi_connection: Any, _connection_record: Any
    ) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
        finally:
            cursor.close()


def _sqlite_lock_path(engine: Engine) -> Path:
    """Return a stable lock-file path for one SQLite database URL.

    The lock lives in the system temporary directory so no sidecar is left in the
    application data directory. URI-style database names are hashed as their full
    URL, which avoids reinterpreting SQLite URI path semantics here.
    """
    database = engine.url.database or ""
    if database.startswith("file:"):
        identifier = str(engine.url)
    else:
        identifier = os.path.normcase(os.path.abspath(database))
    digest = hashlib.sha256(identifier.encode("utf-8")).hexdigest()[:32]
    return Path(tempfile.gettempdir()) / f"anvaya-sqlite-wal-init-{digest}.lock"


def _thread_lock_for(lock_path: Path) -> threading.Lock:
    key = str(lock_path)
    with _THREAD_LOCKS_GUARD:
        lock = _THREAD_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _THREAD_LOCKS[key] = lock
        return lock


def _is_lock_busy(exc: OSError) -> bool:
    if isinstance(exc, BlockingIOError):
        return True
    return exc.errno in {errno.EACCES, errno.EAGAIN, errno.EDEADLK, errno.EBUSY}


def _try_lock(fd: int) -> None:
    if os.name == "nt":
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(fd: int) -> None:
    if os.name == "nt":
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_UN)


@contextmanager
def _cross_process_lock(lock_path: Path, deadline: float) -> Iterator[None]:
    """Hold an OS-level exclusive lock shared by all processes using this DB."""
    try:
        fd = os.open(str(lock_path), os.O_RDWR | os.O_CREAT, 0o600)
    except OSError as exc:
        raise SQLiteInitializationError(
            f"Unable to open SQLite WAL initialization lock {lock_path}: {exc}"
        ) from exc

    try:
        if os.fstat(fd).st_size == 0:
            os.write(fd, b"\0")
        while True:
            try:
                _try_lock(fd)
                break
            except OSError as exc:
                if not _is_lock_busy(exc):
                    raise SQLiteInitializationError(
                        f"Unable to acquire SQLite WAL initialization lock "
                        f"{lock_path}: {exc}"
                    ) from exc
                if time.monotonic() >= deadline:
                    raise SQLiteInitializationError(
                        "Timed out waiting for the SQLite WAL initialization lock."
                    ) from exc
                time.sleep(_LOCK_POLL_SECONDS)

        try:
            yield
        finally:
            _unlock(fd)
    finally:
        os.close(fd)


def _is_sqlite_busy(exc: sqlite3.OperationalError) -> bool:
    message = str(exc).lower()
    return "locked" in message or "busy" in message


def _enable_wal(engine: Engine, deadline: float) -> None:
    """Enable and verify WAL mode while the initialization locks are held."""
    url = engine.url.render_as_string(hide_password=True)
    raw_connection = engine.raw_connection()
    try:
        cursor = raw_connection.cursor()
        try:
            while True:
                try:
                    cursor.execute("PRAGMA journal_mode")
                    row = cursor.fetchone()
                    current = str(row[0]).lower() if row else ""
                    if current == "wal":
                        return

                    cursor.execute("PRAGMA journal_mode = WAL")
                    row = cursor.fetchone()
                    result = str(row[0]).lower() if row else ""
                except sqlite3.OperationalError as exc:
                    if not _is_sqlite_busy(exc):
                        raise SQLiteInitializationError(
                            f"Could not enable WAL for {url}: {exc}"
                        ) from exc
                    if time.monotonic() >= deadline:
                        raise SQLiteInitializationError(
                            f"Timed out enabling WAL for {url} while SQLite was "
                            f"busy: {exc}"
                        ) from exc
                    time.sleep(_LOCK_POLL_SECONDS)
                    continue

                if result == "wal":
                    logger.info("Enabled SQLite WAL journal mode for %s", url)
                    return
                raise SQLiteInitializationError(
                    f"SQLite did not enable WAL for {url}; journal_mode is "
                    f"{result!r}."
                )
        finally:
            cursor.close()
    finally:
        raw_connection.close()


def initialize_database(engine: Engine, *, timeout_ms: int | None = None) -> None:
    """Enable WAL once for a file-backed SQLite database.

    Initialization is serialized across threads and processes. After acquiring
    the locks the current journal mode is rechecked, so a database already in WAL
    mode is left untouched. ``SQLITE_BUSY`` and ``SQLITE_LOCKED`` are retried
    until ``timeout_ms`` expires; other failures raise
    :class:`SQLiteInitializationError` with the database URL in the message.

    Non-SQLite engines and in-memory SQLite databases are no-ops.
    """
    if engine.dialect.name != "sqlite":
        return
    if is_memory_sqlite_url(engine.url):
        return

    timeout = WAL_INIT_TIMEOUT_MS if timeout_ms is None else max(0, int(timeout_ms))
    deadline = time.monotonic() + timeout / 1000.0
    lock_path = _sqlite_lock_path(engine)
    thread_lock = _thread_lock_for(lock_path)

    remaining = deadline - time.monotonic()
    if remaining <= 0 or not thread_lock.acquire(timeout=remaining):
        raise SQLiteInitializationError(
            "Timed out waiting for SQLite WAL initialization for "
            f"{engine.url.render_as_string(hide_password=True)}."
        )

    try:
        with _cross_process_lock(lock_path, deadline):
            _enable_wal(engine, deadline)
    finally:
        thread_lock.release()


def create_database_engine(
    url: str,
    *,
    busy_timeout_ms: int,
    **engine_kwargs: Any,
) -> Engine:
    """Create an engine with SQLite concurrency settings applied consistently."""
    connect_args = dict(engine_kwargs.pop("connect_args", {}) or {})
    connect_args.update(sqlite_connect_args(url, busy_timeout_ms))
    engine = create_engine(url, connect_args=connect_args, **engine_kwargs)
    configure_sqlite_engine(engine, busy_timeout_ms=busy_timeout_ms)
    return engine
