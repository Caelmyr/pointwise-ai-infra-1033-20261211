from dataclasses import replace
from io import StringIO
import unittest

from passwatch.truthlog.contracts import Weather
from passwatch.truthlog.service import by_camera, evidence_gaps, from_rows, inventory, merge, read
from passwatch.truthlog.wire import reader
from passes import SAMPLE


class TestTruthlog(unittest.TestCase):
    def setUp(self):
        self.source = read(SAMPLE)
        self.frame = self.source.captures[0]

    def test_duplicate_conflict(self):
        repeated = merge([self.frame, self.frame])
        self.assertEqual(repeated.copies, 1)
        self.assertEqual(repeated.captures, (self.frame,))
        modified = replace(self.frame, detected=not self.frame.detected)
        with self.assertRaisesRegex(ValueError, 'conflicting observation'):
            merge([self.frame, modified])

    def test_permutation(self):
        replayed = merge(reversed(self.source.captures))
        self.assertEqual(self.source.captures, replayed.captures)
        self.assertEqual(inventory(self.source), inventory(replayed))
        self.assertEqual(self.source.windows, replayed.windows)

    def test_different_camera_may_repeat_counter(self):
        elsewhere = replace(self.frame, camera='west')
        collected = merge([self.frame, elsewhere])
        self.assertEqual(len(collected.captures), 2)
        self.assertEqual(collected.copies, 0)
        self.assertNotEqual(self.frame.identity, elsewhere.identity)

    def test_schema_validates_wire_enums_and_strict_columns(self):
        raw = self.frame.row()
        with self.assertRaisesRegex(ValueError, 'unsupported weather code'):
            from_rows([{**raw, 'weather': 'mild'}])
        with self.assertRaisesRegex(ValueError, 'capture fields'):
            from_rows([{**raw, 'header': 'extra'}])
        with self.assertRaisesRegex(ValueError, 'header'):
            list(reader(StringIO('frame,line\\n1,pass')))

    def test_not_yet_reviewed_is_visible(self):
        gaps = evidence_gaps(self.source, 'pass', 'current')['gaps']
        self.assertEqual([entry['weather'] for entry in gaps], ['clear', 'fog', 'snow'])
        report = by_camera(self.source, 'pass', 'current')
        row = report['east']
        self.assertEqual(row['frames'], 20)
        self.assertEqual(row['missing_truth'], 3)
        self.assertEqual(dict(row['weather']), {'clear': 6, 'fog': 10, 'snow': 4})

    def test_export_import_preserves_unknown_truth(self):
        raw = self.frame.row()
        raw['actual'] = ''
        raw['detected'] = '1'
        raw['frame'] = '120'
        raw['weather'] = 'haze'
        recovered, = from_rows([raw]).captures
        self.assertEqual(recovered.weather, Weather.HAZE)
        self.assertEqual(recovered.frame, 120)
        self.assertTrue(recovered.detected)
        self.assertIsNone(recovered.actual)
