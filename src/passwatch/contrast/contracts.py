from dataclasses import dataclass
from fractions import Fraction


def scalar(value):
    return str(value) if value is not None else None


@dataclass(frozen=True)
class CellChange:
    weather: str
    before_count: int
    after_count: int
    before_rate: Fraction | None
    after_rate: Fraction | None
    eligible: bool

    def report(self):
        return {
            'weather': self.weather,
            'before_negatives': self.before_count,
            'after_negatives': self.after_count,
            'before_false_alarm_rate': scalar(self.before_rate),
            'after_false_alarm_rate': scalar(self.after_rate),
            'paired_support': self.eligible,
        }


@dataclass(frozen=True)
class Comparison:
    line: str
    before: str
    after: str
    previous: Fraction | None
    current: Fraction | None
    cells: tuple[CellChange, ...]

    def scopes(self):
        return tuple(item.weather for item in self.cells if item.eligible)

    def report(self):
        comparable = self.previous is not None and self.current is not None
        return {
            'line': self.line,
            'reference': self.before,
            'observed': self.after,
            'previous_rate': scalar(self.previous),
            'current_rate': scalar(self.current),
            'aggregate_delta': scalar(self.current - self.previous) if comparable else None,
            'weather': [item.report() for item in self.cells],
            'paired_support': list(self.scopes()),
        }