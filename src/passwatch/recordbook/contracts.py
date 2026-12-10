from dataclasses import dataclass


@dataclass(frozen=True)
class IndexItem:
    line: str
    epoch: str
    fingerprint: str
    weather: tuple[str, ...]
    annotated_negatives: int

    def describe(self):
        return {
            'line': self.line,
            'epoch': self.epoch,
            'fingerprint': self.fingerprint,
            'weather': list(self.weather),
            'labelled_negatives': self.annotated_negatives,
        }