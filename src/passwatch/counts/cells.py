from collections import defaultdict

from .contracts import Outcomes, Window


def outcome_column(event):
    if event.actual is None:
        return 4
    if event.actual:
        return 2 if event.detected else 3
    return 0 if event.detected else 1


def bucket(records):
    cells = defaultdict(lambda: [0] * 5)
    for record in records:
        cells[record.weather.value][outcome_column(record)] += 1
    return tuple((key, Outcomes(*cell)) for key, cell in sorted(cells.items()))


def from_row(raw):
    fields = ['false_alarms', 'true_rejects', 'hits', 'misses', 'unreviewed']
    if not isinstance(raw, dict):
        raise ValueError('invalid stratum tally')
    values = [raw.get(key) for key in fields]
    if any(type(value) is not int or value < 0 for value in values):
        raise ValueError('invalid outcome count')
    return Outcomes(*values)


def rehydrate(line, epoch, document):
    cells = document.get('strata')
    if not isinstance(cells, dict):
        raise ValueError('strata missing from stored window')
    parts = tuple((code, from_row(raw)) for code, raw in sorted(cells.items()))
    result = Window(line, epoch, parts)
    if result.report() != document:
        raise ValueError('window totals do not match strata')
    return result