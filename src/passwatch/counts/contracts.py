from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Outcomes:
    false_alarms: int = 0
    true_rejects: int = 0
    hits: int = 0
    misses: int = 0
    unreviewed: int = 0

    @property
    def negatives(self):
        return self.false_alarms + self.true_rejects

    @property
    def positives(self):
        return self.hits + self.misses

    def ratio(self):
        if not self.negatives:
            return None
        return Fraction(self.false_alarms, self.negatives)

    def row(self):
        rate = self.ratio()
        return {
            'false_alarms': self.false_alarms,
            'true_rejects': self.true_rejects,
            'hits': self.hits,
            'misses': self.misses,
            'unreviewed': self.unreviewed,
            'negatives': self.negatives,
            'false_alarm_rate': str(rate) if rate is not None else None,
        }

    def add(self, right):
        values = tuple(a+b for a, b in zip(self.fields(), right.fields(), strict=True))
        return Outcomes(*values)

    def fields(self):
        return self.false_alarms, self.true_rejects, self.hits, self.misses, self.unreviewed


@dataclass(frozen=True)
class Window:
    line: str
    epoch: str
    strata: tuple[tuple[str, Outcomes], ...]

    def cell(self, code):
        return dict(self.strata).get(code, Outcomes())

    def aggregate(self):
        result = Outcomes()
        for _, cell in self.strata:
            result = result.add(cell)
        return result

    def report(self):
        return {
            'line': self.line,
            'epoch': self.epoch,
            'totals': self.aggregate().row(),
            'strata': {weather: tally.row() for weather, tally in self.strata},
        }