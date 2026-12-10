from .compare import compare, restricted_rate
from .contracts import scalar


def bulletin(first, second, minimum=2):
    source = compare(first, second, minimum)
    result = source.report()
    result['on_paired_support'] = {
        'previous': scalar(restricted_rate(source.cells, reference=True)),
        'current': scalar(restricted_rate(source.cells)),
    }
    result['insufficient_support'] = [cell.weather for cell in source.cells if not cell.eligible]
    result['min_negative_examples'] = minimum
    return result


def unsupported_reason(first, second, minimum):
    details = compare(first, second, minimum)
    failures = []
    for cell in details.cells:
        if cell.eligible:
            continue
        failures.append({
            'weather': cell.weather,
            'missing_previous': max(0, minimum - cell.before_count),
            'missing_current': max(0, minimum - cell.after_count),
        })
    return failures


def witness_threshold(first, second, floors):
    return [
        {'min_examples': minimum, 'paired_support': list(compare(first, second, minimum).scopes()),
         'unresolved': unsupported_reason(first, second, minimum)}
        for minimum in floors
    ]


def condition_transitions(first, second, minimum):
    change = compare(first, second, minimum)
    transitions = {}
    for cell in change.cells:
        state = 'paired'
        if cell.before_count < minimum and cell.after_count < minimum:
            state = 'sparse-both'
        elif cell.before_count < minimum:
            state = 'no-reference'
        elif cell.after_count < minimum:
            state = 'no-current'
        transitions[cell.weather] = state
    return {'reference': change.before, 'observed': change.after, 'states': transitions}


def timeline(windows, minimum=2):
    return [
        {'briefing': bulletin(first, second, minimum), 'transition': condition_transitions(first, second, minimum)}
        for first, second in zip(windows, windows[1:])
    ]


def compare_windows(first, second, minimum):
    report = bulletin(first, second, minimum)
    return {
        'reference': report['reference'],
        'observed': report['observed'],
        'common': report['paired_support'],
        'continuity': condition_transitions(first, second, minimum)['states'],
        'required_negative_labels': unsupported_reason(first, second, minimum),
    }


def report_reuse(first, second, minimum):
    report = compare_windows(first, second, minimum)
    return [
        {'weather': state, 'paired': state in report['common'], 'availability': mode}
        for state, mode in sorted(report['continuity'].items())
    ]


def common_population(first, second, minimum):
    source = compare(first, second, minimum)
    return {
        'first_epoch': source.before,
        'second_epoch': source.after,
        'before_negatives': sum(cell.before_count for cell in source.cells if cell.eligible),
        'after_negatives': sum(cell.after_count for cell in source.cells if cell.eligible),
        'missing_conditions': [cell.weather for cell in source.cells if not cell.eligible],
    }
