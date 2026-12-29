"""Open the database and run saved queries."""
import sqlite3
from pathlib import Path

HERE = Path(__file__).parent
DB_PATH = HERE / "helpdesk.db"


def connect(path=DB_PATH):
    """Open the database for writing, creating the tables if needed."""
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    return con


def connect_read_only(path=DB_PATH):
    """Open the database so that nothing can be changed."""
    if not Path(path).exists():
        raise FileNotFoundError("No database yet. Run import_data.py first.")
    con = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def read_query(name):
    return (HERE / "queries" / f"{name}.sql").read_text(encoding="utf-8")
