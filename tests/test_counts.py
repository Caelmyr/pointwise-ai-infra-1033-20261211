from dataclasses import replace
from fractions import Fraction
import unittest

from passwatch.counts.service import combine_windows, coverage, reload, tally, window_labels
from passwatch.truthlog.service import merge, read
from passes import SAMPLE, windows


class TestCounts(unittest.TestCase):
    def setUp(self):
        self.first, self.prior, self.current = windows()
        self.raw = read(SAMPLE)

    def test_epoch_isolation(self):
        before = self.first.report()
        after = self.current.report()
        self.assertEqual(before['totals']['negatives'], 12)
        self.assertEqual(after['totals']['negatives'], 14)
        self.assertNotIn('snow', before['strata'])
        self.assertEqual(after['strata']['snow']['negatives'], 2)
        self.assertEqual(before['totals']['false_alarm_rate'], '5/12')
        self.assertEqual(after['totals']['false_alarm_rate'], '4/7')

    def test_no_negatives(self):
        original = self.raw.captures[0]
        event = replace(original, actual=None)
        period = tally(merge([event]), event.line, event.epoch)
        cell = period.cell(event.weather.value)
        self.assertIsNone(cell.ratio())
        self.assertIsNone(period.report()['totals']['false_alarm_rate'])
        self.assertEqual(cell.unreviewed, 1)

    def test_merged_counts(self):
        frames = list(self.raw.for_window('pass', 'current'))
        parts = [tally(merge(frames[start:start+3]), 'pass', 'current') for start in range(0, len(frames), 3)]
        reunited = combine_windows(*reversed(parts))
        self.assertEqual(reunited, self.current)
        self.assertEqual(reunited.cell('snow').negatives, 2)
        with self.assertRaisesRegex(ValueError, 'different periods'):
            combine_windows(*parts, self.first)

    def test_labels_classify_hard_negatives_and_unknowns(self):
        report = window_labels(self.current)
        self.assertEqual(report['reviewed'], 17)
        self.assertEqual(report['awaiting_truth'], 3)
        self.assertEqual(report['review_subsets']['fog']['observed_positive'], 7)
        self.assertEqual(report['review_subsets']['fog']['errors'], 6)

    def test_reload_will_not_trust_claimed_totals(self):
        packed = self.current.report()
        self.assertEqual(reload(packed), self.current)
        packed['totals']['false_alarms'] += 1
        with self.assertRaisesRegex(ValueError, 'totals'):
            reload(packed)

    def test_support_changes_at_actual_count(self):
        base = coverage(self.current, 3)
        self.assertEqual(base['represented'], ['clear', 'fog'])
        self.assertEqual(base['undersampled'], ['snow'])
        self.assertEqual(base['unreviewed'], 3)
        self.assertIn('snow', coverage(self.current, 2)['represented'])
        self.assertEqual(self.current.cell('clear').ratio(), Fraction(1, 4))
