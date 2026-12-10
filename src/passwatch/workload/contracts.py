from dataclasses import dataclass


@dataclass(frozen=True)
class ComparisonProbe:
    rows: int
    laps: tuple[float, ...]
    peak: int
    cells: int

    def report(self):
        delays = sorted(self.laps)
        floor = (95 * len(delays) + 99) // 100 - 1
        return {
            'observations': self.rows,
            'runs': len(delays),
            'strata': self.cells,
            'p95_ms': delays[floor] * 1000,
            'throughput_per_s': self.rows * len(delays) / sum(delays),
            'peak_bytes': self.peak,
        }


@dataclass(frozen=True)
class ReplayProbe:
    seed: int
    sifts: int
    maximum_observations: int
    mismatches: tuple[int, ...]

    def report(self):
        return {
            'seed': self.seed,
            'sifts': self.sifts,
            'largest_replay': self.maximum_observations,
            'drift': len(self.mismatches),
            'mismatch_rounds': list(self.mismatches),
        }