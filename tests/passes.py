from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from passwatch.console import Console
from passwatch.counts.service import tally
from passwatch.truthlog.service import read

SAMPLE = Path('fixtures/mountain.csv')
MIXED = Path('fixtures/mountain-mixed.csv')


def windows(path=SAMPLE):
    data = read(path)
    return [tally(data, 'pass', epoch) for epoch in ('reference', 'last-shift', 'current')]


class StagedCase(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.app = Console(self.path)
        self.reference, self.prior, self.current = windows()
