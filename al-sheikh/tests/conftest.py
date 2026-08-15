import os
from pathlib import Path

# Ensure a stable, isolated test database path is used for the entire pytest session
test_db_path = str(Path(__file__).resolve().parents[1] / "data" / "test_al_sheikh.db")
os.environ["AL_SHEIKH_DB_PATH"] = test_db_path
