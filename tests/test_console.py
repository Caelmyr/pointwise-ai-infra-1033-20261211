from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json

from passwatch.__main__ import demo, main
from passwatch.console import Console
from passwatch.httpd import query
from passes import SAMPLE, StagedCase


class TestConsole(StagedCase):
    def invoke(self, *args):
        out, errors = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(errors):
            code = main(['--workdir', str(self.path), *map(str, args)])
        return code, json.loads((out if code == 0 else errors).getvalue())

    def test_demo_runs_ingest_to_claim(self):
        result = demo()
        self.assertEqual(result['loaded'], 3)
        self.assertEqual(result['received']['message'], result['published']['message'])
        self.assertTrue(result['received']['available'])
        self.assertEqual(result['received']['dispatch']['team'], 'crew-blue')

    def test_live_cli_state_shared_between_independent_calls(self):
        code, ingested = self.invoke('ingest', SAMPLE)
        self.assertEqual(code, 0)
        self.assertEqual(len(ingested['saved']), 3)
        code, assigned = self.invoke('assign', 'red', 'pass', 'fog')
        self.assertEqual(code, 0)
        self.assertEqual(assigned['revision'], 1)
        code, issued = self.invoke('publish', 'today', 'pass', 'reference', 'current')
        self.assertEqual(code, 0)
        self.assertEqual(issued['queue'][0]['team'], 'red')
        code, receipt = self.invoke('claim', 'red')
        self.assertEqual(code, 0)
        self.assertEqual(receipt['message']['notice'], 'today')
        self.assertEqual(receipt['message']['briefing']['current_rate'], '4/7')
        self.assertFalse(self.invoke('claim', 'red')[1]['available'])

    def test_http_reads_archives_and_scope_reports(self):
        self.app.ingest(SAMPLE)
        self.app.assign('cyan', 'pass', 'snow')
        self.app.publish('reports', 'pass', 'reference', 'current')
        rebooted = Console(self.path)
        status, rows = query(rebooted, '/weather-windows?line=pass')
        self.assertEqual(status, 200)
        self.assertEqual(len(rows['windows']), 3)
        status, message = query(rebooted, '/advisory?line=pass')
        self.assertEqual(status, 200)
        self.assertEqual(message['notice'], 'reports')
        status, roster = query(rebooted, '/patrol-agenda?team=cyan')
        self.assertEqual(status, 200)
        self.assertEqual(roster['duty']['weather'], 'snow')
        self.assertEqual(roster['queue'][0]['notice'], 'reports')
        self.assertEqual(query(rebooted, '/compare')[0], 400)
        self.assertEqual(query(rebooted, '/nothing')[0], 404)

    def test_workflow_inspects_scope_without_editing_archives(self):
        self.app.ingest(SAMPLE)
        code, compared = self.invoke('timeline', 'pass', 'reference', 'last-shift', 'current')
        self.assertEqual(code, 0)
        first, second = compared['period_pairs']
        self.assertEqual(first['transition']['states']['clear'], 'paired')
        self.assertEqual(second['transition']['states']['snow'], 'no-reference')
        code, pending = self.invoke('labels', 'pass', 'current')
        self.assertEqual(code, 0)
        self.assertEqual(pending['awaiting_truth'], 3)
        code, verified = self.invoke('verify')
        self.assertEqual(code, 0)
        self.assertTrue(verified['ok'])
        self.assertEqual(verified['checked'], 3)
