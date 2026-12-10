from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS bulletins (
    notice TEXT PRIMARY KEY,
    line TEXT NOT NULL,
    reference_epoch TEXT NOT NULL,
    observed_epoch TEXT NOT NULL,
    action TEXT NOT NULL CHECK(action IN ('maintain', 'inspect-filters')),
    briefing TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS active_bulletins (
    line TEXT PRIMARY KEY,
    notice TEXT NOT NULL REFERENCES bulletins (notice)
);
CREATE INDEX IF NOT EXISTS bulletin_by_line ON bulletins (line);
"""


@contextmanager
def connect(path, write=False):
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(file, isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript(SCHEMA)
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        with db:
            yield db


def get(db, notice):
    record = db.execute('SELECT * FROM bulletins WHERE notice=?', (notice,)).fetchone()
    if record is None:
        raise ValueError('unknown advisory')
    return record


def install(db, advisory):
    serialized = json.dumps(advisory.briefing, sort_keys=True, separators=(',', ':'))
    row = advisory.key, advisory.line, advisory.reference, advisory.observed, advisory.action, serialized
    db.execute('INSERT OR IGNORE INTO bulletins VALUES (?, ?, ?, ?, ?, ?)', row)
    if tuple(get(db, advisory.key)) != row:
        raise ValueError('notice key already has different contents')
    db.execute("""
        INSERT INTO active_bulletins VALUES (?, ?)
        ON CONFLICT(line) DO UPDATE SET notice=excluded.notice
    """, (advisory.line, advisory.key))