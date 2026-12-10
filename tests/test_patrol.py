from passwatch.console import Console
from passes import SAMPLE, StagedCase


class TestPatrol(StagedCase):
    def setUp(self):
        super().setUp()
        self.app.ingest(SAMPLE)
        self.app.assign('blue', 'pass', 'clear')
        self.app.assign('red', 'pass', 'fog')

    def announce(self, name='notice'):
        return self.app.publish(name, 'pass', 'reference', 'current')

    def test_persisted_claim(self):
        result = self.announce()
        self.assertEqual(len(result['queue']), 2)
        got = self.app.claim('blue')
        self.assertEqual(got['message']['notice'], 'notice')
        self.assertEqual(got['dispatch']['delivered_at'], 1)
        rebooted = Console(self.path)
        self.assertEqual(rebooted.claim('blue'), {'available': False})
        self.assertEqual(rebooted.agenda('blue')['queue'][0]['pending'], False)
        self.assertEqual(rebooted.patrol.delivery(got['dispatch']['item']), got['dispatch'])

    def test_assignment_revisions_are_monotonic(self):
        repeat = self.app.assign('blue', 'pass', 'clear')
        moved = self.app.assign('blue', 'pass', 'rain')
        self.assertEqual(repeat['revision'], 1)
        self.assertEqual(moved['revision'], 2)
        self.assertEqual(self.app.patrol.profile('blue').weather, 'rain')
        self.assertEqual(self.app.roster('pass')['teams_by_weather'], {'rain': ['blue'], 'fog': ['red']})

    def test_delivery_scope_is_route(self):
        self.app.assign('green', 'other', 'clear')
        result = self.announce()
        self.assertNotIn('green', {item['team'] for item in result['queue']})
        self.app.assign('blue', 'other', 'clear')
        self.assertFalse(self.app.claim('blue')['available'])
        self.assertTrue(self.app.agenda('blue')['queue'][0]['pending'])
        self.assertTrue(self.app.claim('red')['available'])

    def test_retrying_publication_does_not_open_recipients_twice(self):
        self.announce()
        self.app.claim('blue')
        self.announce()
        pending = self.app.recipients('notice')['pending']
        self.assertEqual([item['team'] for item in pending], ['red'])
        self.assertFalse(self.app.claim('blue')['available'])
        self.assertEqual(len(self.app.agenda('red')['queue']), 1)

    def test_outbox_claims_in_submission_order(self):
        self.announce('first')
        self.announce('second')
        self.assertEqual(self.app.claim('red')['message']['notice'], 'first')
        self.assertEqual(self.app.claim('red')['message']['notice'], 'second')
        self.assertFalse(self.app.claim('red')['available'])

    def test_unknown_team_is_an_error(self):
        with self.assertRaisesRegex(ValueError, 'unknown patrol'):
            self.app.claim('unregistered')
        with self.assertRaisesRegex(ValueError, 'unknown dispatch'):
            self.app.patrol.delivery(1)
        self.assertEqual(self.app.patrol.roster('elsewhere'), [])
