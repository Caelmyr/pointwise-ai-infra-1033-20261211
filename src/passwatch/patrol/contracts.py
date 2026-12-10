from dataclasses import dataclass


@dataclass(frozen=True)
class Duty:
    team: str
    line: str
    weather: str
    revision: int

    def record(self):
        return {
            'team': self.team,
            'line': self.line,
            'weather': self.weather,
            'revision': self.revision,
        }


@dataclass(frozen=True)
class Dispatch:
    item: int
    team: str
    line: str
    notice: str
    enqueued_at: int
    delivered_at: int | None

    @property
    def pending(self):
        return self.delivered_at is None

    def record(self):
        return {
            'item': self.item,
            'team': self.team,
            'line': self.line,
            'notice': self.notice,
            'enqueued_at': self.enqueued_at,
            'delivered_at': self.delivered_at,
            'pending': self.pending,
        }