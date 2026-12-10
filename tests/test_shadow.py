from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from passwatch.console import Console
from passwatch.contrast.shadow import parse_receipt, receipts, review, scores

BASE = Path('fixtures')
SCORES = BASE / 'shadow-scores.csv'
AGREEMENT = BASE / 'shadow-agreement.jsonl'
DISAGREEMENT = BASE / 'shadow-regressions.jsonl'


class TestShadow(unittest.TestCase):
    def summarize(self, proof=AGREEMENT):
        return review(SCORES, proof, 'pass', 'shift-shadow', 'stable', 'trial')

    def test_same_marginals(self):
        first = self.summarize()
        self.assertEqual(first, self.summarize(DISAGREEMENT))
        self.assertEqual(first['marginals']['fog'], {'stable': {'frames': 4, 'alerts': 2},
                                                    'trial': {'frames': 4, 'alerts': 2}})

    def test_inclusive_threshold(self):
        alerts = {(row.frame.frame, row.version): row.alert for row in scores(SCORES)}
        self.assertFalse(alerts[11, 'trial'])
        self.assertTrue(alerts[13, 'trial'])
        self.assertFalse(alerts[25, 'stable'])
        self.assertTrue(alerts[25, 'trial'])

    def test_receipt_replay_not_new_evidence(self):
        first = receipts(AGREEMENT)
        self.assertEqual(len(first), len(AGREEMENT.read_text().splitlines()) - 1)
        cross = [row for row in first if row.frame.window == 'prior']
        self.assertEqual(len(cross), 1)
        self.assertEqual(self.summarize()['receipt_count'], len(first) - 1)

    def test_late_scores_repair_same_address_and_missing_version(self):
        before = {(row.frame.frame, row.version): row for row in scores(SCORES)}
        late = {(row.frame.frame, row.version): row for row in scores(BASE / 'shadow-complete-scores.csv')}
        self.assertNotEqual(before[22, 'stable'].digest, before[22, 'trial'].digest)
        self.assertNotIn((23, 'trial'), before)
        self.assertEqual(late[22, 'stable'].digest, late[22, 'trial'].digest)
        self.assertEqual(late[23, 'stable'].confidence, late[23, 'trial'].confidence)
        self.assertEqual(before[11, 'stable'], late[11, 'stable'])

    def test_conflicting_duplicate_score_is_rejected(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / 'replay.csv'
            original = SCORES.read_text()
            last = original.splitlines()[-1]
            collision = last.rsplit(',', 1)[0] + ',99'
            target.write_text(original + last + '\n')
            self.assertEqual(scores(target), scores(SCORES))
            target.write_text(original + collision + '\n')
            with self.assertRaisesRegex(ValueError, 'conflicting shadow score'):
                scores(target)

    def test_self_comparison_and_other_window_raise(self):
        with self.assertRaisesRegex(ValueError, 'distinct versions'):
            review(SCORES, AGREEMENT, 'pass', 'shift-shadow', 'trial', 'trial')
        with self.assertRaisesRegex(ValueError, 'no selected shadow'):
            review(SCORES, AGREEMENT, 'pass', 'prior', 'stable', 'trial')

    def test_truth_field_requires_json_boolean(self):
        document = dict(line='pass', window='shift-shadow', camera='east', frame=2, digest='a'*64,
                        account='ada', desk='field', blind=True, obstruction='false')
        with self.assertRaisesRegex(ValueError, 'must be boolean'):
            parse_receipt(document)
        item = parse_receipt({**document, 'obstruction': False})
        self.assertFalse(item.obstruction)
        self.assertTrue(item.blind)

    def test_public_trial_issue_pins_one_key_per_duty_window(self):
        with TemporaryDirectory() as folder:
            app = Console(folder)
            app.assign('red', 'pass', 'fog')
            first = app.shadow_publish(SCORES, AGREEMENT, 'pass', 'shift-shadow', 'stable', 'trial')
            restarted = Console(folder)
            self.assertEqual(restarted.active('pass'), first['message'])
            self.assertEqual(restarted.shadow_publish(SCORES, AGREEMENT, 'pass', 'shift-shadow', 'stable', 'trial'), first)
            with self.assertRaisesRegex(ValueError, 'different contents'):
                restarted.shadow_publish(BASE / 'shadow-complete-scores.csv', BASE / 'shadow-complete.jsonl',
                                         'pass', 'shift-shadow', 'stable', 'trial')
            self.assertEqual(restarted.agenda('red')['queue'], first['queue'])
            self.assertEqual(restarted.claim('red')['message'], first['message'])
            self.assertFalse(restarted.claim('red')['available'])
