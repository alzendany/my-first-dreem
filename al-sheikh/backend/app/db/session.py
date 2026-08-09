import os
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

# Import Base from models to make sure metadata is loaded when calling create_all()
from app.db.models import Base

# Determine the SQLite database file path.
# Default to storing under 'data/al_sheikh.db' relative to the 'al-sheikh' project directory.
DB_PATH = os.getenv("AL_SHEIKH_DB_PATH")
if not DB_PATH:
    # Walk up from this file (al-sheikh/backend/app/db/session.py) to al-sheikh root
    base_dir = Path(__file__).resolve().parents[3]
    if not (base_dir / "data").exists() and (base_dir / "al-sheikh" / "data").exists():
        base_dir = base_dir / "al-sheikh"
    DB_PATH = str(base_dir / "data" / "al_sheikh.db")

# Ensure the parent directory of the database file exists
db_dir = Path(DB_PATH).parent

DATABASE_URL = f"sqlite:///{DB_PATH}"

# Create engine with check_same_thread=False for safe multi-threaded SQLite access in FastAPI
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """
    Enforces foreign keys and configures Write-Ahead Logging (WAL) mode on every connection.
    """
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()

# SessionLocal factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """
    Dependency generator yielding a database session.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """
    Idempotent database initialization function:
    - Creates database directories
    - Creates SQLite database and tables
    - Enforces foreign keys and configures WAL mode (via event listeners)
    """
    # Create the database directory automatically if it does not exist
    db_dir.mkdir(parents=True, exist_ok=True)

    # Create all tables (safe to run more than once)
    Base.metadata.create_all(bind=engine)
