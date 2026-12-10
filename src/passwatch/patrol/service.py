from .contracts import Dispatch, Duty
from .queue import duty, queue, set_duty
from ..truthlog.service import token, weather


class Patrol:
    def __init__(self, path):
        self.path = path

    def assign(self, team, line, weather_code):
        tag = token(team, 'team')
        route = token(line, 'line')
        conditions = weather(weather_code).value
        with queue(self.path, immediate=True) as conn:
            return Duty(*set_duty(conn, tag, route, conditions))

    def profile(self, team):
        with queue(self.path) as conn:
            return Duty(*duty(conn, team))

    def enqueue(self, advisory):
        with queue(self.path, immediate=True) as conn:
            conn.execute("""
                INSERT OR IGNORE INTO outbox(team, line, notice, enqueued_at)
                SELECT team, line, ?, revision FROM patrols WHERE line=?
            """, (advisory.key, advisory.line))
            rows = conn.execute('SELECT * FROM outbox WHERE notice=? ORDER BY item', (advisory.key,))
            return [Dispatch(*row).record() for row in rows]

    def claim(self, team):
        with queue(self.path, immediate=True) as conn:
            staff = Duty(*duty(conn, team))
            raw = conn.execute("""
                SELECT * FROM outbox WHERE team=? AND line=? AND delivered_at IS NULL
                ORDER BY item LIMIT 1
            """, (team, staff.line)).fetchone()
            if not raw:
                return None
            conn.execute('UPDATE outbox SET delivered_at=? WHERE item=?', (staff.revision, raw['item']))
            stored = conn.execute('SELECT * FROM outbox WHERE item=?', (raw['item'],)).fetchone()
            return Dispatch(*stored)

    def peek_next(self, team):
        """Return the earliest undelivered dispatch for the team's current line."""
        with queue(self.path) as conn:
            staff = Duty(*duty(conn, team))
            raw = conn.execute("""
                SELECT * FROM outbox WHERE team=? AND line=? AND delivered_at IS NULL
                ORDER BY item LIMIT 1
            """, (team, staff.line)).fetchone()
            return Dispatch(*raw) if raw is not None else None

    def deliver(self, item, revision):
        """Mark a peeked dispatch delivered at the current duty revision."""
        with queue(self.path, immediate=True) as conn:
            conn.execute('UPDATE outbox SET delivered_at=? WHERE item=? AND delivered_at IS NULL',
                         (revision, item))
            stored = conn.execute('SELECT * FROM outbox WHERE item=?', (item,)).fetchone()
            if stored is None:
                raise ValueError('unknown dispatch item')
            return Dispatch(*stored)

    def pending(self, team):
        with queue(self.path) as conn:
            staff = Duty(*duty(conn, team))
            rows = conn.execute('SELECT * FROM outbox WHERE team=? ORDER BY item', (team,))
            return {'duty': staff.record(), 'queue': [Dispatch(*row).record() for row in rows]}

    def roster(self, line):
        with queue(self.path) as conn:
            rows = conn.execute('SELECT * FROM patrols WHERE line=? ORDER BY team', (line,))
            return [Duty(*row).record() for row in rows]

    def outstanding(self, notice):
        with queue(self.path) as conn:
            rows = conn.execute('SELECT * FROM outbox WHERE notice=? AND delivered_at IS NULL ORDER BY item', (notice,))
            return [Dispatch(*row).record() for row in rows]

    def delivery(self, sequence):
        with queue(self.path) as conn:
            row = conn.execute('SELECT * FROM outbox WHERE item=?', (sequence,)).fetchone()
            if row is None:
                raise ValueError('unknown dispatch item')
            return Dispatch(*row).record()

    def coverage(self, line):
        distribution = {}
        for current in self.roster(line):
            distribution.setdefault(current['weather'], []).append(current['team'])
        return {'line': line, 'teams_by_weather': distribution}

    def awaiting(self, notice):
        return [entry['team'] for entry in self.outstanding(notice)]
