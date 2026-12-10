from pathlib import Path

from .advisory.service import Shelf
from .contrast.service import bulletin, timeline, witness_threshold
from .contrast.shadow import review
from .counts.service import coverage, tally, window_labels
from .patrol.service import Patrol
from .recordbook.service import Book
from .truthlog.service import by_camera, evidence_gaps, inventory, read


class Console:
    def __init__(self, home):
        home = Path(home)
        self.book = Book(home / 'windows.json')
        self.bulletins = Shelf(home / 'briefings.sqlite')
        self.patrol = Patrol(home / 'patrol-office.sqlite')

    def ingest(self, file):
        source = read(file)
        summaries = [tally(source, line, epoch) for line, epoch in source.windows]
        saved = self.book.store(*summaries)
        return {'source': inventory(source), 'saved': [item.describe() for item in saved]}

    def windows(self, line=None):
        return {'windows': self.book.index(line)}

    def describe(self, line, epoch, minimum=2):
        window = self.book.view(line, epoch)
        return {**window.report(), 'coverage': coverage(window, minimum)}

    def _periods(self, line, reference, observed):
        return self.book.view(line, reference), self.book.view(line, observed)

    def score(self, line, reference, observed, minimum=2):
        return bulletin(*self._periods(line, reference, observed), minimum)

    def shadow_review(self, score_file, receipt_file, line, window, approved, candidate):
        return review(score_file, receipt_file, line, window, approved, candidate)

    def sweep(self, line, reference, observed, floors):
        return {'thresholds': witness_threshold(*self._periods(line, reference, observed), floors)}

    def publish(self, notice, line, reference, observed, minimum=2):
        return self._issue(notice, self.score(line, reference, observed, minimum))

    def _issue(self, notice, briefing):
        return self._enqueue(self.bulletins.publish(notice, briefing))

    def shadow_publish(self, score_file, receipt_file, line, window, approved, candidate):
        report = self.shadow_review(score_file, receipt_file, line, window, approved, candidate)
        briefing = {**report, 'reference': approved, 'observed': candidate,
                    'paired_support': sorted(report['marginals']), 'insufficient_support': []}
        return self.issue_shadow(briefing)

    def issue_shadow(self, briefing):
        return self._enqueue(self.bulletins.publish_trial(briefing))

    def _enqueue(self, issue):
        return {'message': issue.message(), 'queue': self.patrol.enqueue(issue)}

    def archive(self, line):
        return {'bulletins': self.bulletins.list(line)}

    def active(self, line):
        return self.bulletins.active(line).message()

    def assign(self, team, line, weather_code):
        return self.patrol.assign(team, line, weather_code).record()

    def claim(self, team):
        delivery = self.patrol.claim(team)
        if delivery is None:
            return {'available': False}
        return {'available': True, 'dispatch': delivery.record(),
                'message': self.bulletins.notice(delivery.notice).message()}

    def agenda(self, team):
        return self.patrol.pending(team)

    def recover(self, notice):
        return self.bulletins.reopen(notice)

    def labels(self, line, epoch):
        return window_labels(self.book.view(line, epoch))

    def cameras(self, file, line, epoch):
        data = read(file)
        return {'cameras': by_camera(data, line, epoch), 'review': evidence_gaps(data, line, epoch)}

    def timeline(self, line, epochs, minimum):
        return {'period_pairs': timeline(self.book.batch(line, epochs), minimum)}

    def verify(self):
        return self.book.verify()

    def roster(self, line):
        return self.patrol.coverage(line)

    def recipients(self, notice):
        advertised = self.bulletins.notice(notice)
        return {'line': advertised.line, 'pending': self.patrol.outstanding(notice)}

    def transitions(self, previous, observed):
        return self.bulletins.compare(previous, observed)
