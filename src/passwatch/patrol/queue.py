from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3

TABLES = """
CREATE TABLE IF NOT EXISTS patrols (
    team TEXT PRIMARY KEY,
    line TEXT NOT NULL,
    weather TEXT NOT NULL,
    revision INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS outbox (
    item INTEGER PRIMARY KEY,
    team TEXT NOT NULL REFERENCES patrols(team),
    line TEXT NOT NULL,
    notice TEXT NOT NULL,
    enqueued_at INTEGER NOT NULL,
    delivered_at INTEGER,
    UNIQUE(team, notice)
);
CREATE INDEX IF NOT EXISTS patrol_outbox ON outbox(team, delivered_at, item);
"""


@contextmanager
def queue(path, immediate=False):
    file = Path(path)
    file.parent.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(file)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        conn.executescript(TABLES)
        conn.execute('BEGIN IMMEDIATE' if immediate else 'BEGIN')
        with conn:
            yield conn


def duty(conn, team):
    raw = conn.execute('SELECT * FROM patrols WHERE team=?', (team,)).fetchone()
    if not raw:
        raise ValueError('unknown patrol team')
    return raw


def set_duty(conn, team, line, weather):
    conn.execute("""
        INSERT INTO patrols VALUES (?, ?, ?, 1)
        ON CONFLICT(team) DO UPDATE SET line=excluded.line, weather=excluded.weather,
            revision=patrols.revision+1
        WHERE patrols.line != excluded.line OR patrols.weather != excluded.weather
    """, (team, line, weather))
    return duty(conn, team)