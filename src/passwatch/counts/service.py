from ..truthlog.service import token, weather
from .cells import bucket, rehydrate
from .contracts import Outcomes, Window


def tally(recording, line, epoch):
    token(line, 'line')
    token(epoch, 'epoch')
    if (line, epoch) not in recording.windows:
        raise ValueError(f'no observations in {line}/{epoch}')
    return Window(line, epoch, bucket(recording.for_window(line, epoch)))


def reload(document):
    line = token(document.get('line'), 'line')
    epoch = token(document.get('epoch'), 'epoch')
    restored = rehydrate(line, epoch, document)
    for code, _ in restored.strata:
        weather(code)
    return restored


def coverage(window, minimum):
    if type(minimum) is not int or minimum < 1:
        raise ValueError('negative support must be positive')
    return {
        'represented': [code for code, tally in window.strata if tally.negatives >= minimum],
        'undersampled': [code for code, tally in window.strata if tally.negatives < minimum],
        'unreviewed': sum(tally.unreviewed for _, tally in window.strata),
    }


def combine_windows(*parts):
    if not parts:
        raise ValueError('supply a period to combine')
    line = parts[0].line
    epoch = parts[0].epoch
    cells = {}
    for source in parts:
        if (source.line, source.epoch) != (line, epoch):
            raise ValueError('count windows belong to different periods')
        for code, outcomes in source.strata:
            cells[code] = cells.get(code, Outcomes()).add(outcomes)
    return Window(line, epoch, tuple(sorted(cells.items())))


def quality_by_weather(window):
    metrics = {}
    for code, outcome in window.strata:
        labels = outcome.negatives + outcome.positives
        reviews = labels + outcome.unreviewed
        adverse = outcome.false_alarms + outcome.misses
        metrics[code] = {
            'reviewed': labels,
            'awaiting_truth': outcome.unreviewed,
            'errors': adverse,
            'examples': reviews,
            'observed_positive': outcome.hits + outcome.false_alarms,
        }
    return metrics


def window_labels(window):
    filtered = quality_by_weather(window)
    return {
        'line': window.line,
        'epoch': window.epoch,
        'review_subsets': filtered,
        'reviewed': sum(row['reviewed'] for row in filtered.values()),
        'awaiting_truth': sum(row['awaiting_truth'] for row in filtered.values()),
    }
