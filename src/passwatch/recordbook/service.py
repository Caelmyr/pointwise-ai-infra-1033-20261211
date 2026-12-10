from .contracts import IndexItem
from .filelock import identity, register
from ..counts.service import reload
from ..truthlog.service import token


def key(line, epoch):
    token(line, 'line')
    token(epoch, 'epoch')
    return line + '/' + epoch


def record(document):
    summary = document['summary']
    fingerprint = document['fingerprint']
    if identity(summary) != fingerprint:
        raise ValueError('window record fingerprint mismatch')
    window = reload(summary)
    return IndexItem(window.line, window.epoch, fingerprint, tuple(dict(window.strata)), window.aggregate().negatives), window


class Book:
    def __init__(self, path):
        self.path = path

    def store(self, *windows):
        incoming = {}
        for window in windows:
            document = window.report()
            index_key = key(window.line, window.epoch)
            current = {'summary': document, 'fingerprint': identity(document)}
            if index_key in incoming and incoming[index_key] != current:
                raise ValueError('duplicate window with changed counts')
            incoming[index_key] = current
        with register(self.path, writing=True) as sections:
            for window_key, item in incoming.items():
                if window_key in sections and sections[window_key] != item:
                    raise ValueError('saved window is immutable')
            sections.update(incoming)
        return [record(item)[0] for item in incoming.values()]

    def view(self, line, epoch):
        address = key(line, epoch)
        with register(self.path) as sections:
            if address not in sections:
                raise ValueError('window has not been saved')
            return record(sections[address])[1]

    def index(self, line=None):
        with register(self.path) as sections:
            headers = [record(sections[name])[0] for name in sorted(sections)]
        return [item.describe() for item in headers if line is None or item.line == line]

    def batch(self, line, epochs):
        with register(self.path) as sections:
            requested = [key(line, epoch) for epoch in epochs]
            missing = [name for name in requested if name not in sections]
            if missing:
                raise ValueError(f'window missing: {missing[0]}')
            return [record(sections[name])[1] for name in requested]

    def verify(self):
        with register(self.path) as sections:
            problems = []
            for name in sorted(sections):
                try:
                    item, _ = record(sections[name])
                    if key(item.line, item.epoch) != name:
                        raise ValueError('window stored under a different key')
                except (ValueError, TypeError, KeyError) as error:
                    problems.append({'window': name, 'error': str(error)})
        return {'ok': not problems, 'checked': len(sections), 'problems': problems}

    def compare_to_record(self, window):
        baseline = self.view(window.line, window.epoch)
        current = window.report()
        earlier = baseline.report()
        checksum = identity(current)
        touched = sorted(set(earlier['strata']) | set(current['strata']))
        return {
            'window': key(window.line, window.epoch),
            'unchanged': checksum == identity(earlier),
            'proposed_digest': checksum,
            'changed_weather': [name for name in touched if earlier['strata'].get(name) != current['strata'].get(name)],
        }

    def digests(self, line):
        headers = self.index(line)
        return {row['epoch']: row['fingerprint'] for row in headers}

    def routes(self):
        return sorted({row['line'] for row in self.index()})
