import argparse
import json
from tempfile import TemporaryDirectory
import sys

from .console import Console
from .workload.service import audit_masking, bench, measurement_series, replay


def build_parser():
    top = argparse.ArgumentParser(description='Monitor mountain pass camera false alarms')
    top.add_argument('--workdir', default='state')
    group = top.add_subparsers(dest='job', required=True)
    words = {
        'ingest': ('file',),
        'describe': ('line', 'epoch'),
        'shadow-review': ('score_file', 'receipt_file', 'line', 'window', 'approved', 'candidate'),
        'shadow-compare': ('score_file', 'receipt_a', 'receipt_b', 'line', 'window', 'approved', 'candidate'),
        'shadow-publish': ('score_file', 'receipt_file', 'line', 'window', 'approved', 'candidate'),
        'score': ('line', 'reference', 'observed'),
        'publish': ('notice', 'line', 'reference', 'observed'),
        'assign': ('team', 'line', 'weather_code'),
        'active': ('line',),
        'archive': ('line',),
        'claim': ('team',),
        'agenda': ('team',),
        'recover': ('notice',),
        'sweep': ('line', 'reference', 'observed'),
        'cameras': ('file', 'line', 'epoch'),
        'labels': ('line', 'epoch'),
        'roster': ('line',),
        'recipients': ('notice',),
        'transitions': ('previous', 'observed'),
    }
    for name, positions in words.items():
        command = group.add_parser(name)
        for position in positions:
            command.add_argument(position)
        if name in ('describe', 'score', 'publish'):
            command.add_argument('--minimum', default=2, type=int)
        if name == 'sweep':
            command.add_argument('floors', nargs='+', type=int)
    group.add_parser('windows').add_argument('--line')
    group.add_parser('demo')
    group.add_parser('verify')
    history = group.add_parser('timeline')
    history.add_argument('line')
    history.add_argument('epochs', nargs='+')
    history.add_argument('--minimum', type=int, default=2)
    series = group.add_parser('series')
    series.add_argument('--initial', type=int, default=250)
    series.add_argument('--repeats', type=int, default=3)
    series.add_argument('--count', type=int, default=3)
    blindness = group.add_parser('masking')
    blindness.add_argument('--size', type=int, default=180)
    blindness.add_argument('--seed', type=int, default=17)
    blindness.add_argument('--threshold', type=int, default=4)
    timing = group.add_parser('bench')
    timing.add_argument('--size', type=int, default=1800)
    timing.add_argument('--repeats', type=int, default=5)
    replay_cmd = group.add_parser('fault-replay')
    replay_cmd.add_argument('--size', type=int, default=96)
    replay_cmd.add_argument('--attempts', type=int, default=12)
    replay_cmd.add_argument('--seed', type=int, default=9)
    serv = group.add_parser('serve')
    serv.add_argument('--port', type=int, default=8080)
    serv.add_argument('--host', default='127.0.0.1')
    return top


def demo():
    with TemporaryDirectory() as workdir:
        app = Console(workdir)
        summary = app.ingest('fixtures/mountain.csv')
        app.assign('crew-blue', 'pass', 'fog')
        out = app.publish('morning-check', 'pass', 'reference', 'last-shift')
        return {'loaded': len(summary['saved']), 'published': out, 'received': app.claim('crew-blue')}


def main(argv=None):
    options = vars(build_parser().parse_args(argv))
    job = options.pop('job')
    app = Console(options.pop('workdir'))
    handles = {'demo': demo, 'bench': bench, 'fault-replay': replay, 'series': measurement_series, 'masking': audit_masking}
    try:
        if job == 'serve':
            from .httpd import serve
            serve(app, **options)
            return 0
        operation = handles.get(job) or getattr(app, job.replace('-', '_'))
        result = operation(**options)
    except (ValueError, OSError) as problem:
        print(json.dumps({'error': str(problem)}), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
