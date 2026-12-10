from collections import Counter
from pathlib import Path

from .contracts import Recording
from .wire import event, reader, token, weather


def merge(captures):
    records = {}
    copies = 0
    for item in captures:
        if item.identity not in records:
            records[item.identity] = item
            continue
        previous = records[item.identity]
        if previous != item:
            raise ValueError(f'conflicting observation {item.identity}')
        copies += 1
    return Recording(tuple(records[key] for key in sorted(records)), copies)


def read(path):
    with Path(path).open(encoding='utf-8', newline='') as source:
        return merge(reader(source))


def from_rows(rows):
    if not isinstance(rows, list) or len(rows) > 100000:
        raise ValueError('expected a bounded list of observations')
    return merge(map(event, rows))


def inventory(recording):
    counts = Counter((row.line, row.epoch, row.weather.value) for row in recording.captures)
    blind = Counter((row.line, row.epoch, row.weather.value) for row in recording.captures if row.actual is None)
    return {
        'copies': recording.copies,
        'captures': len(recording.captures),
        'weather_cells': [
            {'line': line, 'epoch': epoch, 'weather': code, 'captures': counts[line, epoch, code],
             'awaiting_labels': blind[line, epoch, code]}
            for line, epoch, code in sorted(counts)
        ],
    }


def by_camera(recording, line, epoch):
    cameras = {}
    for event in recording.for_window(line, epoch):
        observed = cameras.setdefault(event.camera, {'frames': 0, 'missing_truth': 0, 'weather': Counter()})
        observed['frames'] += 1
        observed['missing_truth'] += event.actual is None
        observed['weather'][event.weather.value] += 1
    return dict(sorted(cameras.items()))


def evidence_gaps(recording, line, epoch):
    incomplete = []
    for event in recording.for_window(line, epoch):
        if event.actual is None:
            incomplete.append({'camera': event.camera, 'frame': event.frame, 'weather': event.weather.value})
    return {'line': line, 'epoch': epoch, 'gaps': incomplete}


def stations(recording, line, epoch):
    return sorted(by_camera(recording, line, epoch))
