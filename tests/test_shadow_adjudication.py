"""Same-image shadow adjudication and scope-gated trial handover."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from passwatch.__main__ import main
from passwatch.console import Console
from passwatch.contrast.shadow import compare_materials, examine, review

BASE = Path(__file__).resolve().parent.parent / 'fixtures'
SCORES = BASE / 'shadow-scores.csv'
AGREEMENT = BASE / 'shadow-agreement.jsonl'
REGRESSIONS = BASE / 'shadow-regressions.jsonl'
COMPLETE_SCORES = BASE / 'shadow-complete-scores.csv'
COMPLETE = BASE / 'shadow-complete.jsonl'

ARGS = ('pass', 'shift-shadow', 'stable', 'trial')


def frame(report, camera, number):
    return next(item for item in report['frames']
                if item['address']['camera'] == camera and item['address']['frame'] == number)


def codes(finding):
    return [reason['code'] for reason in finding['reasons']]


class TestShadowAdjudication(unittest.TestCase):
    def test_legacy_counts_stay_identical_for_both_receipt_sets(self):
        self.assertEqual(review(SCORES, AGREEMENT, *ARGS), review(SCORES, REGRESSIONS, *ARGS))
        first = examine(SCORES, AGREEMENT, *ARGS)
        second = examine(SCORES, REGRESSIONS, *ARGS)
        self.assertEqual(first['marginals'], second['marginals'])
        self.assertEqual(first['receipt_count'], second['receipt_count'])
        self.assertEqual(first['blind_receipt_count'], second['blind_receipt_count'])
        self.assertEqual(first['marginals']['fog'],
                         {'stable': {'frames': 4, 'alerts': 2},
                          'trial': {'frames': 4, 'alerts': 2}})

    def test_agreement_material_clears_clear_fog_rain_but_not_snow(self):
        report = examine(SCORES, AGREEMENT, *ARGS)
        self.assertEqual(report['summary'],
                         {'frames': 14, 'agreed': 3, 'improved': 6,
                          'regressed': 0, 'pending': 5})
        self.assertEqual(report['scope'], ['clear', 'fog', 'rain'])

        fog = report['weather_report']['fog']
        self.assertTrue(fog['adoptable'])
        self.assertEqual(fog['improved_count'], 4)
        self.assertEqual({(item['address']['camera'], item['address']['frame'])
                          for item in fog['improved']},
                         {('east', 11), ('east', 13), ('west', 12), ('west', 14)})
        for item in fog['improved']:
            self.assertEqual(item['status'], 'improved')
            self.assertEqual(item['verdict']['correct_version'], 'trial')
            self.assertEqual(item['verdict']['account_count'], 2)
            self.assertEqual(item['verdict']['desk_count'], 2)

        snow = report['weather_report']['snow']
        self.assertFalse(snow['adoptable'])
        self.assertEqual(snow['pending_count'], 5)
        self.assertEqual(codes(frame(report, 'east', 21)), ['conflicting_opinions'])
        self.assertEqual(codes(frame(report, 'east', 23)), ['missing_candidate_version'])
        self.assertEqual(codes(frame(report, 'east', 25)), ['same_desk_only'])
        self.assertEqual(codes(frame(report, 'west', 22)), ['digest_mismatch'])
        self.assertEqual(codes(frame(report, 'west', 26)), ['same_account_only'])

    def test_producer_desk_non_blind_and_wrong_digest_receipts_are_audited_out(self):
        report = examine(SCORES, AGREEMENT, *ARGS)
        f26 = frame(report, 'west', 26)
        excluded = {(item['account'], item['desk'], item['reason_code'])
                    for item in f26['audit']['excluded']}
        self.assertIn(('mina', 'vision', 'producer_side_receipt'), excluded)
        self.assertIn(('mina', 'field', 'different_digest_receipt'), excluded)
        self.assertEqual(f26['audit']['qualified_votes'], 2)
        self.assertEqual(codes(f26), ['same_account_only'])

        f25 = frame(report, 'east', 25)
        excluded_25 = {(item['account'], item['desk'], item['reason_code'])
                       for item in f25['audit']['excluded']}
        self.assertIn(('mina', 'field', 'non_blind_receipt'), excluded_25)
        self.assertEqual(codes(f25), ['same_desk_only'])

        f13 = frame(report, 'east', 13)
        self.assertEqual(f13['status'], 'improved')
        self.assertEqual({v['account'] for v in f13['verdict']['votes']}, {'ada', 'mina'})
        self.assertNotIn(('backup', 'safety'),
                         {(v['account'], v['desk']) for v in f13['verdict']['votes']})

    def test_agreement_is_not_truth_even_when_decisions_match(self):
        report = examine(SCORES, AGREEMENT, *ARGS)
        f31 = frame(report, 'east', 31)
        self.assertEqual(f31['relation'], 'agree')
        self.assertEqual(f31['status'], 'agreed')
        self.assertIsNone(f31['verdict'])
        self.assertFalse(f31['agreement']['both_alert'])
        f23_initial = frame(report, 'east', 23)
        self.assertEqual(f23_initial['status'], 'pending')

    def test_regression_material_confirms_two_fog_withdrawals_or_false_adds(self):
        report = examine(SCORES, REGRESSIONS, *ARGS)
        self.assertEqual(report['summary'],
                         {'frames': 14, 'agreed': 3, 'improved': 4,
                          'regressed': 2, 'pending': 5})
        self.assertEqual(report['scope'], ['clear', 'rain'])
        fog = report['weather_report']['fog']
        self.assertFalse(fog['adoptable'])
        regressed = {(item['address']['camera'], item['address']['frame']): item
                     for item in fog['regressed']}
        self.assertEqual(set(regressed), {('east', 11), ('east', 13)})
        self.assertTrue(regressed[('east', 11)]['verdict']['obstruction'])
        self.assertEqual(regressed[('east', 11)]['verdict']['correct_version'], 'stable')
        self.assertFalse(regressed[('east', 13)]['verdict']['obstruction'])
        self.assertEqual(regressed[('east', 13)]['verdict']['correct_version'], 'stable')

    def test_complete_snapshot_repairs_snow_and_unlocks_full_scope(self):
        report = examine(COMPLETE_SCORES, COMPLETE, *ARGS)
        self.assertEqual(report['summary'],
                         {'frames': 14, 'agreed': 4, 'improved': 10,
                          'regressed': 0, 'pending': 0})
        self.assertEqual(report['scope'], ['clear', 'fog', 'rain', 'snow'])
        snow = report['weather_report']['snow']
        self.assertTrue(snow['adoptable'])
        f22 = frame(report, 'west', 22)
        self.assertTrue(f22['pair_confirmed'])
        self.assertEqual(f22['status'], 'improved')
        f23 = frame(report, 'east', 23)
        self.assertTrue(f23['pair_confirmed'])
        self.assertEqual(f23['status'], 'agreed')
        self.assertTrue(f23['agreement']['both_alert'])
        f21 = frame(report, 'east', 21)
        self.assertEqual(f21['status'], 'improved')
        self.assertFalse(f21['verdict']['obstruction'])
        f26 = frame(report, 'west', 26)
        self.assertEqual(f26['status'], 'improved')
        self.assertEqual({v['desk'] for v in f26['verdict']['votes']}, {'dispatch', 'field'})

    def test_compare_materials_isolates_the_two_fog_flips(self):
        comparison = compare_materials(SCORES, AGREEMENT, REGRESSIONS, *ARGS)
        self.assertTrue(comparison['same_alert_marginals'])
        self.assertTrue(comparison['same_receipt_counts'])
        self.assertEqual(comparison['scope_a'], ['clear', 'fog', 'rain'])
        self.assertEqual(comparison['scope_b'], ['clear', 'rain'])
        diffs = {(item['address']['camera'], item['address']['frame']): item
                 for item in comparison['frame_differences']}
        self.assertEqual(set(diffs), {('east', 11), ('east', 13)})
        self.assertEqual(diffs[('east', 11)]['material_a']['status'], 'improved')
        self.assertEqual(diffs[('east', 11)]['material_b']['status'], 'regressed')


class TestHandoverClaimScope(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def test_shift_transfer_restart_block_return_claim_once_and_readback(self):
        app = Console(self.path)
        # Team starts on the permitted clear post before the announcement exists.
        self.assertEqual(app.assign('crew-dawn', 'pass', 'clear')['revision'], 1)
        app.assign('crew-fog', 'pass', 'fog')
        app.assign('crew-snow', 'pass', 'snow')

        issued = app.shadow_publish(SCORES, AGREEMENT, *ARGS)
        notice = issued['message']['notice']
        self.assertTrue(notice.startswith('trial-'))
        self.assertEqual(issued['message']['briefing']['issued_scope'],
                         ['clear', 'fog', 'rain'])
        self.assertEqual(issued['message']['briefing']['insufficient_support'], ['snow'])
        self.assertEqual({row['team'] for row in issued['queue']},
                         {'crew-dawn', 'crew-fog', 'crew-snow'})

        # Same arguments in a restarted archive are the same pinned issue.
        restarted = Console(self.path)
        self.assertEqual(restarted.shadow_publish(SCORES, AGREEMENT, *ARGS), issued)

        # Transfer to the same line's snow post and restart the program.
        moved = restarted.assign('crew-dawn', 'pass', 'snow')
        self.assertEqual(moved['revision'], 2)
        agenda = Console(self.path).agenda('crew-dawn')
        self.assertEqual(agenda['duty']['weather'], 'snow')
        self.assertTrue(agenda['queue'][0]['pending'])
        self.assertIsNone(agenda['queue'][0]['delivered_at'])

        blocked = Console(self.path).claim('crew-dawn')
        self.assertFalse(blocked['available'])
        self.assertFalse(blocked.get('delivered', True))
        self.assertEqual(blocked['blocked']['code'], 'weather_out_of_scope')
        self.assertEqual(blocked['blocked']['issued_scope'], ['clear', 'fog', 'rain'])

        # The blocked attempt must not write a delivery.
        readback = Console(self.path).agenda('crew-dawn')
        self.assertEqual(readback['queue'][0]['notice'], notice)
        self.assertTrue(readback['queue'][0]['pending'])
        self.assertIsNone(readback['queue'][0]['delivered_at'])
        pending = Console(self.path).recipients(notice)['pending']
        self.assertIn('crew-dawn', [row['team'] for row in pending])

        # Back to a permitted weather; the original item is claimable once.
        returned = Console(self.path).assign('crew-dawn', 'pass', 'clear')
        self.assertEqual(returned['revision'], 3)
        received = Console(self.path).claim('crew-dawn')
        self.assertTrue(received['available'])
        self.assertEqual(received['message']['notice'], notice)
        self.assertEqual(received['dispatch']['enqueued_at'], 1)
        self.assertEqual(received['dispatch']['delivered_at'], 3)

        # Exactly one delivery record; a second claim finds nothing.
        self.assertEqual(Console(self.path).claim('crew-dawn'), {'available': False})
        final_agenda = Console(self.path).agenda('crew-dawn')
        self.assertEqual(len(final_agenda['queue']), 1)
        self.assertEqual(final_agenda['queue'][0]['delivered_at'], 3)
        self.assertFalse(final_agenda['queue'][0]['pending'])

        # Other posts observe the same scope rule.
        fog_claim = Console(self.path).claim('crew-fog')
        self.assertTrue(fog_claim['available'])
        self.assertEqual(fog_claim['dispatch']['delivered_at'], 1)
        snow_claim = Console(self.path).claim('crew-snow')
        self.assertFalse(snow_claim['available'])
        self.assertEqual(snow_claim['blocked']['code'], 'weather_out_of_scope')
        self.assertEqual([row['team'] for row in Console(self.path).recipients(notice)['pending']],
                         ['crew-snow'])

        # Late complete snapshot cannot widen the already pinned shift key.
        with self.assertRaisesRegex(ValueError, 'different contents'):
            Console(self.path).shadow_publish(COMPLETE_SCORES, COMPLETE, *ARGS)

        # Read-back of the pinned announcement survives restart.
        self.assertEqual(Console(self.path).active('pass')['notice'], notice)
        self.assertEqual(Console(self.path).archive('pass')['bulletins'][-1]['notice'], notice)

    def test_complete_snapshot_archive_can_issue_full_scope_and_snow_claims(self):
        app = Console(self.path)
        app.assign('crew-snow', 'pass', 'snow')
        issued = app.shadow_publish(COMPLETE_SCORES, COMPLETE, *ARGS)
        self.assertEqual(issued['message']['briefing']['issued_scope'],
                         ['clear', 'fog', 'rain', 'snow'])
        self.assertEqual(issued['message']['briefing']['insufficient_support'], [])
        received = Console(self.path).claim('crew-snow')
        self.assertTrue(received['available'])
        self.assertEqual(received['message']['notice'], issued['message']['notice'])
        self.assertEqual(received['dispatch']['delivered_at'], 1)
        self.assertEqual(Console(self.path).claim('crew-snow'), {'available': False})

    def test_cli_shadow_review_and_compare_emit_verdicts(self):
        out, errors = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(errors):
            code = main(['--workdir', str(self.path), 'shadow-review',
                         str(SCORES), str(AGREEMENT), *ARGS])
        self.assertEqual(code, 0, errors.getvalue())
        report = json.loads(out.getvalue())
        self.assertEqual(report['scope'], ['clear', 'fog', 'rain'])
        self.assertEqual(report['summary']['pending'], 5)

        out = StringIO()
        with redirect_stdout(out), redirect_stderr(errors):
            code = main(['--workdir', str(self.path), 'shadow-compare',
                         str(SCORES), str(AGREEMENT), str(REGRESSIONS), *ARGS])
        self.assertEqual(code, 0, errors.getvalue())
        comparison = json.loads(out.getvalue())
        self.assertEqual(len(comparison['frame_differences']), 2)

        out = StringIO()
        with redirect_stdout(out), redirect_stderr(errors):
            code = main(['--workdir', str(self.path), 'shadow-publish',
                         str(SCORES), str(AGREEMENT), *ARGS])
        self.assertEqual(code, 0, errors.getvalue())
        published = json.loads(out.getvalue())
        self.assertTrue(published['message']['notice'].startswith('trial-'))


if __name__ == '__main__':
    unittest.main()
