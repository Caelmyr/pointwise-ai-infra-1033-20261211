import unittest

from passwatch.workload.fixtures import blind_audit, build_snapshot, scrambled
from passwatch.workload.service import audit_masking, bench, comparison, measurement_series, replay, reproducibility_check


class TestWorkload(unittest.TestCase):
    def test_seed(self):
        sample = build_snapshot(24, 99)
        self.assertEqual(sample, build_snapshot(24, 99))
        self.assertNotEqual(sample, build_snapshot(24, 100))
        self.assertEqual(len({row.identity for row in sample}), 24)
        self.assertTrue(reproducibility_check(24, 99, 99)['same_summary'])
        self.assertGreater(reproducibility_check(24, 99, 100)['changed_predictions'], 0)

    def test_replay_keeps_one_observation_per_frame(self):
        sample = build_snapshot(68, 17)
        replayed = scrambled(sample, 22)
        self.assertGreater(len(replayed), len(sample))
        self.assertEqual(comparison(sample), comparison(replayed))
        self.assertEqual({row.identity for row in sample}, {row.identity for row in replayed})

    def test_removing_reviews_never_changes_model_alarm(self):
        sample = build_snapshot(81, 17)
        missing = tuple(blind_audit(sample, 17, 3))
        before = [frame.detected for frame in sample]
        after = [frame.detected for frame in missing]
        self.assertEqual(before, after)
        summary = audit_masking(81, 3, 17)
        self.assertGreater(summary['unknown_after'], summary['unknown_before'])
        self.assertTrue(set(summary['support_after']) <= set(summary['support_before']))

    def test_bench_measures_runtime_and_memory(self):
        result = bench(28, 2)
        self.assertEqual(result['observations'], 28)
        self.assertEqual(result['runs'], 2)
        self.assertEqual(result['strata'], 4)
        self.assertGreater(result['peak_bytes'], 0)
        self.assertGreater(result['p95_ms'], 0)
        self.assertGreater(result['throughput_per_s'], 0)

    def test_replay_covers_multiple_holdout_patterns(self):
        report = replay(48, 7, 5)
        self.assertEqual(report['seed'], 5)
        self.assertEqual(report['sifts'], 7)
        self.assertGreater(report['largest_replay'], 48)
        self.assertEqual(report['mismatch_rounds'], [])
        self.assertEqual(report['drift'], 0)

    def test_scale_series_reflects_actual_input_size(self):
        result = measurement_series(8, 1, 3)
        self.assertEqual(result['base'], 8)
        self.assertEqual([row['observations'] for row in result['samples']], [8, 16, 32])
        self.assertTrue(all(row['runs'] == 1 for row in result['samples']))
        with self.assertRaisesRegex(ValueError, 'series'):
            measurement_series(7, 1, 100)
