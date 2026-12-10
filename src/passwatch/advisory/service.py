from fractions import Fraction
from hashlib import sha256
import json

from .contracts import Advisory
from .shelf import connect, get, install
from ..truthlog.service import token


def inflate(row):
    return Advisory(row['notice'], row['line'], row['reference_epoch'], row['observed_epoch'], row['action'],
                    json.loads(row['briefing']))


def action_for(rate):
    if rate is None:
        raise ValueError('cannot advise when no negative frames are labelled')
    return 'inspect-filters' if Fraction(rate) >= Fraction(1, 3) else 'maintain'


class Shelf:
    def __init__(self, path):
        self.path = path

    def publish(self, notice, report):
        return self._publish(notice, report, action_for(report['current_rate']))

    def publish_trial(self, report):
        line = token(report['line'], 'line')
        window = token(report['window'], 'window')
        address = f'{line}/{window}'.encode()
        notice = 'trial-' + sha256(address).hexdigest()[:24]
        return self._publish(notice, report, 'maintain')

    def _publish(self, notice, report, recommendation):
        route = token(report['line'], 'line')
        item = Advisory(token(notice, 'notice'), route, report['reference'], report['observed'], recommendation, report)
        with connect(self.path, write=True) as db:
            install(db, item)
        return item

    def notice(self, notice):
        with connect(self.path) as db:
            return inflate(get(db, notice))

    def active(self, line):
        with connect(self.path) as db:
            key = db.execute('SELECT notice FROM active_bulletins WHERE line=?', (line,)).fetchone()
            if not key:
                raise ValueError('no published advisory for line')
            return inflate(get(db, key['notice']))

    def list(self, line):
        with connect(self.path) as db:
            rows = db.execute('SELECT * FROM bulletins WHERE line=? ORDER BY notice', (line,))
            return [inflate(row).message() for row in rows]

    def reopen(self, notice):
        with connect(self.path, write=True) as db:
            item = inflate(get(db, notice))
            install(db, item)
        return item.message()

    def index(self, line):
        with connect(self.path) as db:
            result = db.execute(
                'SELECT b.*, b.notice = a.notice AS active FROM bulletins AS b '
                'LEFT JOIN active_bulletins AS a USING(line) WHERE b.line=? ORDER BY b.rowid DESC',
                (line,),
            )
            return [
                {'notice': row['notice'], 'active': bool(row['active']), 'action': row['action'],
                 'reference': row['reference_epoch'], 'observed': row['observed_epoch']}
                for row in result
            ]

    def compare(self, previous, observed):
        with connect(self.path) as db:
            earlier = inflate(get(db, previous))
            later = inflate(get(db, observed))
        if earlier.line != later.line:
            raise ValueError('advisories apply to different lines')
        previous_support = set(earlier.briefing['paired_support'])
        current_support = set(later.briefing['paired_support'])
        return {
            'line': earlier.line,
            'before': previous,
            'after': observed,
            'action_changed': earlier.action != later.action,
            'gained_support': sorted(current_support - previous_support),
            'lost_support': sorted(previous_support - current_support),
        }

    def material(self, notice, line):
        issue = self.notice(notice)
        if issue.line != line:
            raise ValueError('advisory belongs to a different line')
        return {'notice': issue.key, 'subject': issue.line, 'report': issue.briefing}

    def active_in(self, lines):
        return {line: self.active(line).key for line in lines}

    def pending_review(self, notice):
        issue = self.notice(notice)
        return tuple(issue.briefing['insufficient_support'])
