from fractions import Fraction

from .contracts import CellChange, Comparison


def compare(first, second, minimum):
    if type(minimum) is not int or minimum < 1:
        raise ValueError('invalid support threshold')
    if first.line != second.line or first.epoch == second.epoch:
        raise ValueError('comparison needs distinct windows for one line')
    before = dict(first.strata)
    after = dict(second.strata)
    weather = []
    for code in sorted(before.keys() | after.keys()):
        previous = first.cell(code)
        current = second.cell(code)
        enough = min(previous.negatives, current.negatives) >= minimum
        weather.append(CellChange(code, previous.negatives, current.negatives, previous.ratio(), current.ratio(), enough))
    return Comparison(first.line, first.epoch, second.epoch, first.aggregate().ratio(), second.aggregate().ratio(), tuple(weather))


def restricted_rate(cells, reference=False):
    weight = 0
    numerator = Fraction(0)
    for item in cells:
        if item.eligible:
            support = item.before_count if reference else item.after_count
            rate = item.before_rate if reference else item.after_rate
            numerator += support * rate
            weight += support
    return numerator / weight if weight else None