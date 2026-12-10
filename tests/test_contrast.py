from dataclasses import replace
import unittest

from passwatch.contrast.service import bulletin, compare_windows, report_reuse, timeline, witness_threshold
from passes import MIXED, windows


class TestContrast(unittest.TestCase):
    def setUp(self):
        self.reference, self.prior, self.current = windows()

    def test_same_aggregate_different_conditional_patterns(self):
        _, _, mixed = windows(MIXED)
        first = bulletin(self.reference, self.current)
        second = bulletin(self.reference, mixed)
        self.assertEqual(first['aggregate_delta'], second['aggregate_delta'])
        self.assertEqual(first['current_rate'], '4/7')
        self.assertEqual(first['weather'][0]['after_false_alarm_rate'], '1/4')
        self.assertEqual(second['weather'][0]['after_false_alarm_rate'], '1/2')
        self.assertEqual(first['weather'][1]['before_false_alarm_rate'], '3/4')
        self.assertEqual(second['weather'][1]['after_false_alarm_rate'], '2/3')

    def test_unpaired_scope_stays_observable(self):
        result = compare_windows(self.reference, self.current, 2)
        self.assertEqual(result['common'], ['clear', 'fog'])
        self.assertEqual(result['continuity']['snow'], 'no-reference')
        self.assertEqual(result['required_negative_labels'], [
            {'weather': 'snow', 'missing_previous': 2, 'missing_current': 0},
        ])
        backward = compare_windows(self.current, self.reference, 2)
        self.assertEqual(backward['continuity']['snow'], 'no-current')

    def test_no_common_support_returns_no_subtotal(self):
        report = bulletin(self.reference, self.current, 20)
        self.assertEqual(report['on_paired_support'], {'previous': None, 'current': None})
        self.assertEqual(report['paired_support'], [])
        self.assertEqual(report['insufficient_support'], ['clear', 'fog', 'snow'])
        self.assertEqual(report['min_negative_examples'], 20)
        reuse = report_reuse(self.reference, self.current, 20)
        self.assertTrue(all(row['availability'] == 'sparse-both' for row in reuse))

    def test_cross_route_comparison_declines(self):
        for invalid in (self.reference, replace(self.current, line='other')):
            with self.subTest(invalid=invalid.epoch), self.assertRaisesRegex(ValueError, 'distinct windows'):
                bulletin(self.reference, invalid)

    def test_timeline_uses_adjacent_saved_windows(self):
        old, new = timeline([self.reference, self.prior, self.current])
        self.assertEqual(old['briefing']['aggregate_delta'], '0')
        self.assertEqual(old['transition']['states'], {'clear': 'paired', 'fog': 'paired'})
        self.assertEqual(new['briefing']['reference'], 'last-shift')
        self.assertEqual(new['transition']['states']['snow'], 'no-reference')
        self.assertEqual(timeline([self.reference]), [])

    def test_threshold_gates_both_windows(self):
        results = witness_threshold(self.reference, self.current, [2, 5, 8])
        self.assertEqual([item['paired_support'] for item in results], [['clear', 'fog'], [], []])
        gaps = results[1]['unresolved']
        self.assertEqual(gaps[0]['missing_current'], 1)
        self.assertEqual(gaps[1]['missing_previous'], 1)
        self.assertEqual(gaps[2]['missing_current'], 3)
