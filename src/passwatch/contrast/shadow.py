"""Shadow-run exports and the current marginal comparison."""

from collections import defaultdict
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import re

from ..truthlog.service import token, weather

SCORES = ('line', 'window', 'camera', 'frame', 'digest', 'weather', 'version', 'producer', 'score')
RECEIPT = frozenset(('line', 'window', 'camera', 'frame', 'digest', 'account', 'desk', 'blind', 'obstruction'))
DIGEST = re.compile(r'[a-f0-9]{64}')
FRAME = re.compile(r"[0-9]{1,10}")
SCORE = re.compile(r'0|[1-9][0-9]?|100')
ALERT = 50


@dataclass(frozen=True, order=True)
class FrameKey:
    line: str
    window: str
    camera: str
    frame: int

    @classmethod
    def parse(cls, row):
        value = row['frame']
        if isinstance(value, str) and FRAME.fullmatch(value):
            value = int(value)
        if type(value) is not int or not 0 <= value < 10**10:
            raise ValueError('invalid shadow frame number')
        return cls(token(row['line'], 'line'), token(row['window'], 'window'), token(row['camera'], 'camera'), value)


@dataclass(frozen=True)
class Score:
    frame: FrameKey
    digest: str
    weather: str
    version: str
    producer: str
    confidence: int

    @property
    def alert(self):
        return self.confidence >= ALERT


@dataclass(frozen=True)
class Receipt:
    frame: FrameKey
    digest: str
    account: str
    desk: str
    blind: bool
    obstruction: bool


def identity(value):
    if not isinstance(value, str) or not DIGEST.fullmatch(value):
        raise ValueError('invalid image digest')
    return value


def parse_score(row):
    if set(row) != set(SCORES) or not all(isinstance(value, str) for value in row.values()):
        raise ValueError('invalid shadow score fields')
    if not SCORE.fullmatch(row['score']):
        raise ValueError('score must be an integer in [0, 100]')
    return Score(FrameKey.parse(row), identity(row['digest']), weather(row['weather']).value,
                 token(row['version'], 'version'), token(row['producer'], 'producer'), int(row['score']))


def parse_receipt(row):
    if not isinstance(row, dict) or row.keys() != RECEIPT:
        raise ValueError('invalid adjudication fields')
    if type(row['blind']) is not bool or type(row['obstruction']) is not bool:
        raise ValueError('adjudication flags must be boolean')
    return Receipt(FrameKey.parse(row), identity(row['digest']), token(row['account'], 'account'),
                   token(row['desk'], 'desk'), row['blind'], row['obstruction'])


def scores(source):
    scorebook = {}
    with Path(source).open(newline='', encoding='utf-8') as file:
        reader = csv.DictReader(file, strict=True)
        if tuple(reader.fieldnames or ()) != SCORES:
            raise ValueError('unrecognized shadow scores header')
        for row in reader:
            item = parse_score(row)
            key = (item.frame, item.version)
            prior = scorebook.setdefault(key, item)
            if prior != item:
                raise ValueError(f'conflicting shadow score on CSV line {reader.line_num}')
    return tuple(scorebook[key] for key in sorted(scorebook))


def receipts(source):
    found = {}
    with Path(source).open(encoding='utf-8') as file:
        for number, line in enumerate(file, 1):
            if line.strip():
                try:
                    claimed = parse_receipt(json.loads(line))
                except ValueError as error:
                    raise ValueError(f'adjudication line {number}: {error}') from error
                found[claimed] = None
    return tuple(found)


def review(score_file, receipt_file, line, window, approved, candidate):
    route = token(line, 'line')
    period = token(window, 'window')
    versions = (token(approved, 'approved version'), token(candidate, 'candidate version'))
    if versions[0] == versions[1]:
        raise ValueError('shadow comparison needs distinct versions')
    batches = defaultdict(lambda: {version: {'frames': 0, 'alerts': 0} for version in versions})
    for row in scores(score_file):
        if (row.frame.line, row.frame.window) == (route, period) and row.version in versions:
            bucket = batches[row.weather][row.version]
            bucket['frames'] += 1
            bucket['alerts'] += row.alert
    if not batches:
        raise ValueError('no selected shadow scores')
    local = [row for row in receipts(receipt_file) if (row.frame.line, row.frame.window) == (route, period)]
    return {'line': route, 'window': period, 'versions': list(versions), 'threshold': ALERT,
            'marginals': dict(batches), 'receipt_count': len(local), 'blind_receipt_count': sum(row.blind for row in local)}
