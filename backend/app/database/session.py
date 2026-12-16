"""
Database Session & Connection Engine
"""
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.app.config import settings
from backend.app.database.engine import create_database_engine

# SQLite uses a configurable busy timeout on every connection. File-backed WAL
# activation is a serialized initialization step performed by init_db(), Alembic
# and the test fixtures, not by ordinary connection creation. Non-SQLite URLs
# receive the same engine construction without SQLite-specific options.
engine = create_database_engine(
    settings.DATABASE_URL,
    busy_timeout_ms=settings.SQLITE_BUSY_TIMEOUT_MS,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Dependency for yielding request database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
