from dataclasses import replace
from fractions import Fraction
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from passwatch.console import Console
from passwatch.contrast.service import bulletin, common_population
from passwatch.counts.service import tally
from passwatch.truthlog.service import evidence_gaps, from_rows, merge, read, stations
from passwatch.workload.service import by_condition, comparison, reproducibility_check
from passes import MIXED, SAMPLE, StagedCase


class TestFieldUse(StagedCase):
    def test_two_separate_stations_cannot_relabel_archived_windows(self):
        first = self.app.ingest(SAMPLE)
        self.assertEqual(len(first['saved']), 3)
        another = Console(self.path / 'another')
        second = another.ingest(MIXED)
        summary = {row['epoch']: row['fingerprint'] for row in second['saved']}
        self.assertEqual(another.book.digests('pass'), summary)
        first_view = self.app.book.digests('pass')
        self.assertEqual(first_view['reference'], summary['reference'])
        self.assertNotEqual(first_view['current'], summary['current'])
        with self.assertRaisesRegex(ValueError, 'saved window is immutable'):
            self.app.ingest(MIXED)
        self.assertEqual(self.app.book.digests('pass'), first_view)
        self.assertEqual(self.app.verify()['checked'], 3)
        self.assertEqual(another.verify()['checked'], 3)
        self.assertEqual(another.score('pass', 'reference', 'current')['aggregate_delta'],
                         self.app.score('pass', 'reference', 'current')['aggregate_delta'])

    def test_window_digest_equivalence_for_duplicate_frames(self):
        records = read(SAMPLE)
        items = list(records.captures)
        extras = items[:13]
        randomizer = Random(27)
        randomizer.shuffle(items)
        replay = from_rows([row.row() for row in [*items, *extras]])
        self.assertEqual(replay.copies, len(extras))
        self.assertEqual(replay.available(), records.available())
        clean_summary = tally(records, 'pass', 'current')
        replay_summary = tally(replay, 'pass', 'current')
        self.assertEqual(clean_summary, replay_summary)
        clean, = self.app.book.store(clean_summary)
        replayed, = self.app.book.store(replay_summary)
        self.assertEqual(clean, replayed)
        self.assertEqual(stations(replay, 'pass', 'current'), ['east'])
        self.assertTrue(self.app.book.verify()['ok'])

    def test_missing_snow_reference_has_same_label_count_as_reported(self):
        common = common_population(self.reference, self.current, 2)
        self.assertEqual(common['before_negatives'], 12)
        self.assertEqual(common['after_negatives'], 12)
        self.assertEqual(common['missing_conditions'], ['snow'])
        dense = common_population(self.reference, self.current, 6)
        self.assertEqual(dense['before_negatives'], 0)
        self.assertEqual(dense['after_negatives'], 0)
        self.assertEqual(dense['missing_conditions'], ['clear', 'fog', 'snow'])
        single = read(SAMPLE)
        solid = evidence_gaps(single, 'pass', 'current')['gaps']
        self.assertIn('snow', {row['weather'] for row in solid})
        fog = [row for row in solid if row['weather'] == 'fog']
        self.assertEqual(len(fog), 1)
        self.assertEqual(fog[0]['camera'], 'east')

    def test_route_transfer_can_leave_pending_item_for_original_line(self):
        self.app.ingest(SAMPLE)
        for team in ('alpha', 'beta'):
            self.app.assign(team, 'pass', 'fog')
        release = self.app.publish('dawn', 'pass', 'reference', 'last-shift')
        self.assertEqual(self.app.bulletins.active_in(['pass']), {'pass': 'dawn'})
        self.assertEqual(self.app.patrol.awaiting('dawn'), ['alpha', 'beta'])
        self.app.assign('alpha', 'valley', 'snow')
        restarted = Console(self.path)
        self.assertFalse(restarted.claim('alpha')['available'])
        self.assertTrue(restarted.agenda('alpha')['queue'][0]['pending'])
        self.assertTrue(restarted.claim('beta')['available'])
        self.assertEqual(restarted.patrol.awaiting('dawn'), ['alpha'])
        returned = restarted.assign('alpha', 'pass', 'fog')
        self.assertEqual(returned['revision'], 3)
        received = restarted.claim('alpha')
        self.assertEqual(received['message'], release['message'])
        self.assertEqual(received['dispatch']['enqueued_at'], 1)
        self.assertEqual(received['dispatch']['delivered_at'], 3)
        self.assertEqual(restarted.patrol.awaiting('dawn'), [])

    def test_line_reports_are_independent_even_with_identical_frames(self):
        initial = read(SAMPLE)
        different_line = [replace(row, line='creek') for row in initial.captures]
        double = merge([*initial.captures, *different_line])
        rows = [tally(double, line, epoch) for line, epoch in double.windows]
        items = self.app.book.store(*rows)
        self.assertEqual(len(items), 6)
        self.app.assign('red', 'pass', 'fog')
        self.app.assign('green', 'creek', 'fog')
        a = self.app.publish('route-pass', 'pass', 'reference', 'current')
        b = self.app.publish('route-creek', 'creek', 'reference', 'current')
        self.assertEqual(a['message']['briefing']['current_rate'], b['message']['briefing']['current_rate'])
        self.assertEqual(a['queue'][0]['team'], 'red')
        self.assertEqual(b['queue'][0]['team'], 'green')
        self.assertEqual(self.app.active('creek')['notice'], 'route-creek')
        self.assertEqual(self.app.active('pass')['notice'], 'route-pass')
        self.assertEqual(self.app.claim('green')['message']['notice'], 'route-creek')

    def test_monitor_only_has_evidence_in_its_observed_holdout_ranges(self):
        scenarios = by_condition(120, 11)
        self.assertEqual(scenarios['baseline'], 'reference')
        self.assertEqual(scenarios['compared'], 'shift')
        self.assertEqual(set(scenarios['weather']), {'clear', 'fog', 'rain', 'snow'})
        self.assertTrue(all(min(pair) > 0 for pair in scenarios['weather'].values()))
        stable = reproducibility_check(120, 11, 11)
        shifted = reproducibility_check(120, 11, 12)
        self.assertTrue(stable['same_summary'])
        self.assertEqual(stable['changed_labels'], 0)
        self.assertFalse(shifted['same_input'])
        self.assertGreater(shifted['changed_predictions'], 0)
        self.assertGreater(shifted['changed_labels'], 0)

    def test_label_delivery_decisions_distinguish_revisions(self):
        self.app.ingest(SAMPLE)
        self.app.assign('red', 'pass', 'clear')
        self.app.assign('white', 'pass', 'snow')
        old = self.app.publish('old', 'pass', 'reference', 'last-shift')
        self.assertEqual(self.app.claim('red')['message'], old['message'])
        self.app.assign('red', 'pass', 'fog')
        self.app.assign('white', 'other', 'snow')
        amended = self.app.publish('amended', 'pass', 'reference', 'current')
        self.assertEqual(amended['message']['briefing']['insufficient_support'], ['snow'])
        self.assertEqual(len(amended['queue']), 1)
        red = self.app.claim('red')
        self.assertEqual(red['dispatch']['delivered_at'], 2)
        self.assertEqual(red['message']['notice'], 'amended')
        self.assertFalse(self.app.claim('white')['available'])
        self.assertEqual(self.app.book.verify()['problems'], [])

    def test_strata_fixed_across_publication_consumer(self):
        self.app.ingest(SAMPLE)
        self.app.assign('gold', 'pass', 'clear')
        archived = self.app.describe('pass', 'current')
        result = self.app.publish('new', 'pass', 'reference', 'current')['message']
        check = Console(self.path)
        claimed = check.claim('gold')
        self.assertEqual(claimed['message'], result)
        self.assertEqual(check.describe('pass', 'current'), archived)
        report = claimed['message']['briefing']
        self.assertEqual(Fraction(report['aggregate_delta']), Fraction(13, 84))
        self.assertEqual(report['on_paired_support']['current'], '7/12')
        self.assertEqual(report['on_paired_support']['previous'], '5/12')
        self.assertEqual(report['paired_support'], ['clear', 'fog'])
        self.assertEqual(report['insufficient_support'], ['snow'])

    def test_active_pointer_recovery_preserves_reference_gaps(self):
        self.app.ingest(SAMPLE)
        self.assertEqual(self.app.book.routes(), ['pass'])
        original = self.app.publish('spring', 'pass', 'reference', 'last-shift')
        current = self.app.publish('winter', 'pass', 'reference', 'current')
        self.assertEqual(self.app.bulletins.pending_review('winter'), ('snow',))
        self.assertEqual(self.app.bulletins.pending_review('spring'), ())
        self.app.recover('spring')
        self.assertEqual(self.app.active('pass'), original['message'])
        self.assertEqual(self.app.bulletins.notice('winter').message(), current['message'])
        self.assertEqual(self.app.bulletins.pending_review('winter'), ('snow',))

    def test_empty_truth_does_not_enter_denominator_after_scan(self):
        before = self.current.report()['totals']
        source = read(SAMPLE)
        pending = tuple(frame for frame in source.for_window('pass', 'current') if frame.actual is None)
        resolved = [replace(frame, actual=False) for frame in pending]
        unchanged = [frame for frame in source.for_window('pass', 'current') if frame.actual is not None]
        revised = tally(merge([*resolved, *unchanged]), 'pass', 'current').report()['totals']
        self.assertEqual(before['unreviewed'], len(pending))
        self.assertEqual(revised['unreviewed'], 0)
        self.assertEqual(revised['negatives'], before['negatives'] + len(resolved))
        self.assertEqual(revised['false_alarms'], before['false_alarms'] + len(resolved))
        self.assertEqual(revised['hits'], before['hits'])
