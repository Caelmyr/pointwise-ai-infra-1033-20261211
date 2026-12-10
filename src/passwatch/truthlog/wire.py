import csv
import re

from .contracts import Event, Weather

HEADER = ('line', 'epoch', 'camera', 'frame', 'weather', 'detected', 'actual')
SLUG = re.compile(r'[a-z][a-z0-9-]{0,30}')
FRAME = re.compile(r'[0-9]{1,10}')


def token(value, label):
    if not isinstance(value, str) or not SLUG.fullmatch(value):
        raise ValueError(f'invalid {label}')
    return value


def weather(value):
    try:
        return Weather(value)
    except ValueError as error:
        raise ValueError('unsupported weather code') from error


def answer(value, optional=False):
    if optional and value in ('', None):
        return None
    if type(value) is bool:
        return value
    if value in ('0', '1'):
        return value == '1'
    raise ValueError('expected binary truth value')


def event(raw):
    if not isinstance(raw, dict) or set(raw) != set(HEADER):
        raise ValueError('invalid capture fields')
    frame = raw['frame']
    if isinstance(frame, str) and FRAME.fullmatch(frame):
        frame = int(frame)
    if type(frame) is not int or not 0 <= frame < 10**10:
        raise ValueError('invalid frame number')
    return Event(
        token(raw['line'], 'line'), token(raw['epoch'], 'epoch'),
        token(raw['camera'], 'camera'), frame, weather(raw['weather']),
        answer(raw['detected']), answer(raw['actual'], optional=True),
    )


def reader(stream):
    csv_rows = csv.DictReader(stream, strict=True)
    if tuple(csv_rows.fieldnames or ()) != HEADER:
        raise ValueError('unrecognized truth export header')
    for item in csv_rows:
        try:
            yield event(item)
        except ValueError as error:
            raise ValueError(f'capture line {csv_rows.line_num}: {error}') from error