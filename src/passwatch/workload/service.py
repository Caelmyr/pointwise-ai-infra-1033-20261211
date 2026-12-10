from time import perf_counter
import tracemalloc

from .contracts import ComparisonProbe, ReplayProbe
from .fixtures import blind_audit, build_snapshot, scrambled
from ..truthlog.service import merge
from ..counts.service import tally
from ..contrast.service import bulletin


def comparison(captures):
    recording = merge(captures)
    earlier = tally(recording, 'ridge', 'reference')
    later = tally(recording, 'ridge', 'shift')
    return bulletin(earlier, later)


def bench(size, repeats, seed=17):
    if not 1 <= repeats <= 30:
        raise ValueError('invalid benchmark repeats')
    rows = build_snapshot(size, seed)
    delays = []
    tracemalloc.start()
    try:
        for _ in range(repeats):
            start = perf_counter()
            answer = comparison(rows)
            delays.append(perf_counter() - start)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return ComparisonProbe(size, tuple(delays), peak, len(answer['weather'])).report()


def replay(size, attempts, seed):
    if not 1 <= attempts <= 120:
        raise ValueError('invalid replay count')
    rows = build_snapshot(size, seed)
    largest = 0
    bad = []
    for ordinal in range(attempts):
        blinded = tuple(blind_audit(rows, seed + ordinal, 5))
        replayed = scrambled(blinded, seed - ordinal)
        largest = max(largest, len(replayed))
        if comparison(blinded) != comparison(replayed):
            bad.append(ordinal)
    return ReplayProbe(seed, attempts, largest, tuple(bad)).report()


def audit_masking(size, threshold, seed):
    if not 2 <= threshold <= 20:
        raise ValueError('masking threshold is out of range')
    rows = build_snapshot(size, seed)
    blinded = list(blind_audit(rows, seed, threshold))
    before = comparison(rows)
    after = comparison(blinded)
    return {
        'unknown_before': sum(frame.actual is None for frame in rows),
        'unknown_after': sum(frame.actual is None for frame in blinded),
        'support_before': before['paired_support'],
        'support_after': after['paired_support'],
        'potentially_changed': before['aggregate_delta'] != after['aggregate_delta'],
    }


def measurement_series(initial, repeats, count):
    if not 1 <= count <= 6 or not 8 <= initial <= 200000 // 2**(count-1):
        raise ValueError('timing series outside range')
    measurements = []
    for step in range(count):
        measurements.append(bench(initial * 2**step, repeats))
    return {'base': initial, 'samples': measurements}


def reproducibility_check(size, first_seed, second_seed):
    first = build_snapshot(size, first_seed)
    second = build_snapshot(size, second_seed)
    return {
        'same_input': first == second,
        'same_summary': comparison(first) == comparison(second),
        'changed_labels': sum(a.actual != b.actual for a, b in zip(first, second, strict=True)),
        'changed_predictions': sum(a.detected != b.detected for a, b in zip(first, second, strict=True)),
    }


def by_condition(size, seed):
    result = comparison(build_snapshot(size, seed))
    return {
        'baseline': result['reference'],
        'compared': result['observed'],
        'weather': {row['weather']: [row['before_negatives'], row['after_negatives']] for row in result['weather']},
        'paired_support': result['paired_support'],
        'insufficient_support': result['insufficient_support'],
    }
