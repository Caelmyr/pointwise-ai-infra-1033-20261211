from dataclasses import dataclass


@dataclass(frozen=True)
class Advisory:
    key: str
    line: str
    reference: str
    observed: str
    action: str
    briefing: dict

    def message(self):
        return {
            'notice': self.key,
            'line': self.line,
            'reference': self.reference,
            'observed': self.observed,
            'action': self.action,
            'briefing': self.briefing,
        }