from fractions import Fraction

from passwatch.advisory.service import Shelf, action_for
from passwatch.contrast.service import bulletin
from passes import StagedCase


class TestShelf(StagedCase):
    def setUp(self):
        super().setUp()
        self.old = bulletin(self.reference, self.prior)
        self.new = bulletin(self.reference, self.current)

    def test_action_threshold_matches_false_alarm_share(self):
        self.assertEqual(action_for(Fraction(1, 3)), 'inspect-filters')
        self.assertEqual(action_for(Fraction(1, 4)), 'maintain')
        with self.assertRaisesRegex(ValueError, 'no negative frames'):
            action_for(None)

    def test_active_advisory_survives_reopen(self):
        published = self.app.bulletins.publish('breakfast', self.old)
        reopen = Shelf(self.path / 'briefings.sqlite')
        self.assertEqual(reopen.active('pass'), published)
        self.assertEqual(reopen.notice('breakfast').briefing, self.old)
        self.assertEqual(reopen.index('pass')[0]['observed'], 'last-shift')

    def test_notice_id_cannot_mean_two_windows(self):
        self.app.bulletins.publish('today', self.old)
        with self.assertRaisesRegex(ValueError, 'different contents'):
            self.app.bulletins.publish('today', self.new)
        self.assertEqual(self.app.bulletins.notice('today').observed, 'last-shift')
        self.assertEqual(len(self.app.archive('pass')['bulletins']), 1)

    def test_reopen_previous_advisory(self):
        self.app.bulletins.publish('earlier', self.old)
        self.app.bulletins.publish('later', self.new)
        self.assertEqual(self.app.active('pass')['notice'], 'later')
        restored = self.app.recover('earlier')
        self.assertEqual(restored['notice'], 'earlier')
        self.assertEqual(self.app.active('pass'), restored)
        earlier, later = sorted(self.app.bulletins.index('pass'), key=lambda item: item['notice'])
        self.assertTrue(earlier['active'])
        self.assertFalse(later['active'])

    def test_advisory_diff_reports_supported_scope(self):
        self.app.bulletins.publish('first', self.old)
        smaller = {**self.new, 'paired_support': ['fog']}
        self.app.bulletins.publish('second', smaller)
        change = self.app.transitions('first', 'second')
        self.assertEqual(change['lost_support'], ['clear'])
        self.assertEqual(change['gained_support'], [])
        self.assertFalse(change['action_changed'])
        self.assertEqual(self.app.bulletins.material('second', 'pass')['report'], smaller)
        with self.assertRaisesRegex(ValueError, 'different line'):
            self.app.bulletins.material('second', 'other')

    def test_advisory_index_separates_lines(self):
        self.app.bulletins.publish('first', self.old)
        self.app.bulletins.publish('second', {**self.new, 'line': 'valley'})
        self.assertEqual(self.app.active('valley')['notice'], 'second')
        self.assertEqual(self.app.active('pass')['notice'], 'first')
        self.assertEqual(len(self.app.bulletins.index('valley')), 1)
        with self.assertRaisesRegex(ValueError, 'different lines'):
            self.app.transitions('first', 'second')
