from dataclasses import replace
import json

from passwatch.recordbook.service import Book
from passes import MIXED, StagedCase, windows


class TestBook(StagedCase):
    def test_window_cache_survives_reopen(self):
        markers = self.app.book.store(self.reference, self.current)
        old, new = markers
        reopened = Book(self.path / 'windows.json')
        self.assertEqual(reopened.view('pass', 'reference'), self.reference)
        self.assertEqual(reopened.view('pass', 'current'), self.current)
        self.assertNotEqual(old.fingerprint, new.fingerprint)
        self.assertEqual(reopened.batch('pass', ['current', 'reference']), [self.current, self.reference])

    def test_immutable_epoch(self):
        self.app.book.store(self.current)
        _, _, changed = windows(MIXED)
        info = self.app.book.compare_to_record(changed)
        self.assertFalse(info['unchanged'])
        self.assertEqual(info['changed_weather'], ['clear', 'fog'])
        with self.assertRaisesRegex(ValueError, 'immutable'):
            self.app.book.store(self.reference, changed)
        self.assertEqual(self.app.book.view('pass', 'current'), self.current)
        self.assertEqual(len(self.app.book.index()), 1)

    def test_repeated_submission_matches_fingerprint(self):
        first, = self.app.book.store(self.current)
        second, = self.app.book.store(self.current, self.current)
        self.assertEqual(first, second)
        self.assertEqual(self.app.book.verify()['checked'], 1)
        self.assertTrue(self.app.book.compare_to_record(self.current)['unchanged'])

    def test_integrity_check_finds_tampered_window(self):
        self.app.book.store(self.reference, self.current)
        path = self.path / 'windows.json'
        doctor = json.loads(path.read_bytes())
        doctor['summaries']['pass/current']['summary']['totals']['false_alarms'] += 1
        path.write_text(json.dumps(doctor))
        failure = self.app.verify()
        self.assertFalse(failure['ok'])
        self.assertEqual(failure['checked'], 2)
        issue, = failure['problems']
        self.assertEqual(issue['window'], 'pass/current')
        self.assertIn('fingerprint', issue['error'])

    def test_lookup_batches_do_not_partially_return(self):
        self.app.book.store(self.reference, replace(self.current, line='upper'))
        with self.assertRaisesRegex(ValueError, 'pass/current'):
            self.app.book.batch('pass', ['reference', 'current'])
        self.assertEqual(len(self.app.book.index('pass')), 1)
        self.assertEqual(len(self.app.book.index('upper')), 1)
        self.assertEqual(self.app.book.index('missing'), [])

    def test_empty_recordbook_reports_no_data(self):
        self.assertEqual(self.app.verify(), {'ok': True, 'checked': 0, 'problems': []})
        self.assertEqual(self.app.windows(), {'windows': []})
        with self.assertRaisesRegex(ValueError, 'not been saved'):
            self.app.describe('pass', 'reference')
