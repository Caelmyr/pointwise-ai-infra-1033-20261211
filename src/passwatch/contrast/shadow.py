"""Shadow-run exports and same-image blind adjudication."""

from collections import Counter, defaultdict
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


# ---------------------------------------------------------------------------
# Same-image frame adjudication
#
# A capture is addressed by (line, window, camera, frame).  Two version runs
# are comparable only when both score rows exist and share image digest and
# weather.  Equal alert decisions are a comparison result only; the truth of
# a flipped frame may only come from independent blind receipts that match the
# same address *and* the same digest, with at least two distinct accounts and
# two distinct review desks.  Receipts from the model producer desk and
# non-blind receipts never count.
# ---------------------------------------------------------------------------

WEATHER_ORDER = ('clear', 'fog', 'rain', 'snow', 'haze')

STATUS_AGREED = 'agreed'
STATUS_IMPROVED = 'improved'
STATUS_REGRESSED = 'regressed'
STATUS_PENDING = 'pending'

MIN_DISTINCT_ACCOUNTS = 2
MIN_DISTINCT_DESKS = 2

REASON_TEXT = {
    'missing_approved_version': '缺少稳定版评分行，两版未同时到齐，无法比较同图判定',
    'missing_candidate_version': '缺少试验版评分行，两版未同时到齐，无法比较同图判定',
    'digest_mismatch': '同地址两版图像摘要不一致，无法确认是同一张抓拍',
    'weather_mismatch': '同地址两版天气标注不一致，无法确认同图同条件',
    'no_blind_vote': '翻转帧没有同地址、同摘要的合格独立盲裁来件',
    'same_account_only': '合格盲裁只来自同一个账号，不满足至少两个不同账号',
    'same_desk_only': '合格盲裁只来自同一个审阅台，不满足至少两个不同审阅台',
    'conflicting_opinions': '资格合格的盲裁对是否存在阻障给出冲突结论，保留待核',
    'producer_side_receipt': '来件来自模型产出方台站，模型产出方来件无效',
    'non_blind_receipt': '来件不是盲裁（blind=false），不能作为盲裁结论',
    'different_digest_receipt': '来件摘要与待核图像摘要不同，是同地址的另一张图',
    'pair_not_confirmed': '两版抓拍尚未确认同图，该地址下的裁决不进入结论',
}


def address_ref(key):
    return {'line': key.line, 'window': key.window, 'camera': key.camera, 'frame': key.frame}


def reason(code, **details):
    return {'code': code, 'message': REASON_TEXT[code], **details}


def score_view(item):
    return {'version': item.version, 'score': item.confidence, 'alert': item.alert,
            'digest': item.digest, 'weather': item.weather, 'producer': item.producer}


def receipt_view(item):
    return {'account': item.account, 'desk': item.desk, 'blind': item.blind,
            'obstruction': item.obstruction, 'digest': item.digest}


def _frame_report(key, rows, address_receipts, approved, candidate):
    ref = address_ref(key)
    finding = {
        'address': ref,
        'weather': None,
        'digest': None,
        'versions': {
            approved: score_view(rows[approved]) if approved in rows else None,
            candidate: score_view(rows[candidate]) if candidate in rows else None,
        },
        'pair_confirmed': False,
        'relation': 'unpaired',
        'status': STATUS_PENDING,
        'agreement': None,
        'verdict': None,
        'reasons': [],
        'audit': {'address_receipts': 0, 'qualified_votes': 0, 'excluded': []},
    }
    finding['audit']['address_receipts'] = sum(item.frame == key for item in address_receipts)
    approved_row = rows.get(approved)
    candidate_row = rows.get(candidate)

    if approved_row is None or candidate_row is None:
        if approved_row is None:
            finding['reasons'].append(reason('missing_approved_version'))
        if candidate_row is None:
            finding['reasons'].append(reason('missing_candidate_version'))
        finding['weather'] = (approved_row or candidate_row).weather
        return finding

    finding['weather'] = approved_row.weather
    if approved_row.digest != candidate_row.digest:
        finding['reasons'].append(reason('digest_mismatch', **{
            f'{approved}_digest': approved_row.digest,
            f'{candidate}_digest': candidate_row.digest}))
        return finding
    if approved_row.weather != candidate_row.weather:
        finding['reasons'].append(reason('weather_mismatch', **{
            f'{approved}_weather': approved_row.weather,
            f'{candidate}_weather': candidate_row.weather}))
        return finding

    finding['digest'] = approved_row.digest
    finding['pair_confirmed'] = True
    approved_alert = approved_row.alert
    candidate_alert = candidate_row.alert
    finding['relation'] = 'agree' if approved_alert == candidate_alert else 'flip'

    if approved_alert == candidate_alert:
        # Agreement is a comparison outcome, not proof that either run is right.
        finding['status'] = STATUS_AGREED
        finding['agreement'] = {
            'decision': 'alert' if approved_alert else 'clear',
            'both_alert': approved_alert,
            'approved_alert': approved_alert,
            'candidate_alert': candidate_alert,
            'note': '两版判定一致仅表示比较结果，不代表两版都判对',
        }
        return finding

    producer_desks = {approved_row.producer, candidate_row.producer}
    votes = []
    excluded = []
    for item in sorted((r for r in address_receipts if r.frame == key),
                      key=lambda r: (r.account, r.desk, r.obstruction)):
        view = receipt_view(item)
        if item.digest != approved_row.digest:
            excluded.append({**view, 'reason_code': 'different_digest_receipt',
                             'reason': REASON_TEXT['different_digest_receipt']})
        elif not item.blind:
            excluded.append({**view, 'reason_code': 'non_blind_receipt',
                             'reason': REASON_TEXT['non_blind_receipt']})
        elif item.desk in producer_desks or item.account in producer_desks:
            excluded.append({**view, 'reason_code': 'producer_side_receipt',
                             'reason': REASON_TEXT['producer_side_receipt'],
                             'producer_desks': sorted(producer_desks)})
        else:
            votes.append(item)

    finding['audit']['excluded'] = excluded
    finding['audit']['qualified_votes'] = len(votes)

    panel_reasons = []
    accounts = sorted({item.account for item in votes})
    desks = sorted({item.desk for item in votes})
    if not votes:
        panel_reasons.append(reason('no_blind_vote'))
    else:
        if len(accounts) < MIN_DISTINCT_ACCOUNTS:
            panel_reasons.append(reason('same_account_only', accounts=accounts,
                                        distinct_accounts=len(accounts)))
        if len(desks) < MIN_DISTINCT_DESKS:
            panel_reasons.append(reason('same_desk_only', desks=desks,
                                        distinct_desks=len(desks)))
        opinions = sorted({item.obstruction for item in votes}, key=str)
        if len(opinions) > 1:
            panel_reasons.append(reason('conflicting_opinions', opinions=opinions))

    finding['reasons'] = panel_reasons
    if panel_reasons:
        return finding

    truth = votes[0].obstruction
    candidate_right = candidate_alert == truth
    approved_right = approved_alert == truth
    finding['status'] = STATUS_IMPROVED if candidate_right else STATUS_REGRESSED
    finding['verdict'] = {
        'obstruction': truth,
        'correct_version': candidate if candidate_right else approved,
        'wrong_version': approved if candidate_right else candidate,
        'account_count': len(accounts),
        'desk_count': len(desks),
        'accounts': accounts,
        'desks': desks,
        'votes': [receipt_view(item) for item in votes],
        'basis': 'same address and same digest; independent blind panel with '
                 'at least two distinct accounts and two distinct desks',
    }
    return finding


def _weather_cells(findings, marginals):
    buckets = defaultdict(list)
    for item in findings:
        buckets[item['weather'] or 'unknown'].append(item)
    cells = {}
    for weather, items in buckets.items():
        items.sort(key=lambda item: (item['address']['camera'], item['address']['frame']))
        by_status = {status: [item for item in items if item['status'] == status]
                     for status in (STATUS_AGREED, STATUS_IMPROVED, STATUS_REGRESSED, STATUS_PENDING)}
        paired = [item for item in items if item['pair_confirmed']]
        pending = by_status[STATUS_PENDING]
        regressed = by_status[STATUS_REGRESSED]
        cell = {
            'weather': weather,
            'frame_count': len(items),
            'paired_count': len(paired),
            'counts': marginals.get(weather, {}),
            'agreed_count': len(by_status[STATUS_AGREED]),
            'improved_count': len(by_status[STATUS_IMPROVED]),
            'regressed_count': len(regressed),
            'pending_count': len(pending),
            'agreed': by_status[STATUS_AGREED],
            'improved': by_status[STATUS_IMPROVED],
            'regressed': regressed,
            'pending': pending,
        }
        if paired and not pending and not regressed:
            cell['adoptable'] = True
            cell['decision'] = 'adopt-trial'
            cell['decision_reason'] = '该天气有同图配对，且无待核帧和已证实退化，可采用试验版公告'
        else:
            cell['adoptable'] = False
            cell['decision'] = 'keep-original-procedure'
            blockers = []
            if not paired:
                blockers.append('没有可确认的同图配对')
            if pending:
                blockers.append(f'{len(pending)} 帧待核')
            if regressed:
                blockers.append(f'{len(regressed)} 帧已证实退化')
            cell['decision_reason'] = '；'.join(blockers) + '，本班该天气继续沿用原规程'
        cells[weather] = cell
    return cells


def ordered_weathers(cells):
    present = set(cells)
    return [weather for weather in WEATHER_ORDER if weather in present] + \
           sorted(weather for weather in present if weather not in WEATHER_ORDER)


def examine(score_file, receipt_file, line, window, approved, candidate):
    """Full same-image comparison for one score snapshot and one receipt set."""
    headline = review(score_file, receipt_file, line, window, approved, candidate)
    route, period = headline['line'], headline['window']
    approved_version, candidate_version = headline['versions']

    score_rows = [row for row in scores(score_file)
                  if (row.frame.line, row.frame.window) == (route, period)
                  and row.version in (approved_version, candidate_version)]
    receipt_rows = [row for row in receipts(receipt_file)
                    if (row.frame.line, row.frame.window) == (route, period)]

    grouped = defaultdict(dict)
    for row in score_rows:
        grouped[row.frame][row.version] = row

    findings = [_frame_report(key, grouped[key], receipt_rows,
                              approved_version, candidate_version)
                for key in sorted(grouped)]
    cells = _weather_cells(findings, headline['marginals'])
    weather_order = ordered_weathers(cells)
    scope = [weather for weather in weather_order if cells[weather]['adoptable']]
    blocked = [
        {
            'weather': weather,
            'decision': cells[weather]['decision'],
            'reason': cells[weather]['decision_reason'],
            'pending_frames': [item['address'] for item in cells[weather]['pending']],
            'regressed_frames': [item['address'] for item in cells[weather]['regressed']],
        }
        for weather in weather_order if not cells[weather]['adoptable']
    ]
    counts = Counter(item['status'] for item in findings)
    return {
        **headline,
        'rule': {
            'alert_threshold': ALERT,
            'same_image_requires': ['line', 'window', 'camera', 'frame', 'digest', 'weather'],
            'min_distinct_accounts': MIN_DISTINCT_ACCOUNTS,
            'min_distinct_desks': MIN_DISTINCT_DESKS,
            'blind_only_for_flips': True,
            'model_producer_receipts_invalid': True,
            'identical_resubmissions_count_once': True,
            'adoption_requirement': 'weather has same-image pairs and zero pending frames and zero confirmed regressions',
        },
        'weather_report': {weather: cells[weather] for weather in weather_order},
        'weather_order': weather_order,
        'frames': findings,
        'scope': scope,
        'blocked': blocked,
        'summary': {
            'frames': len(findings),
            'agreed': counts[STATUS_AGREED],
            'improved': counts[STATUS_IMPROVED],
            'regressed': counts[STATUS_REGRESSED],
            'pending': counts[STATUS_PENDING],
        },
        'notes': [
            '两版判定一致只作为比较结果，不代表两版都判对。',
            '翻转抓拍只有同地址同摘要、至少两个不同账号且不同审阅台的独立盲裁才能给出是否真有阻障的结论。',
            '盲裁冲突、只有同台或同账号、两版无法确认同图的帧一律保留待核。',
        ],
    }


def compare_materials(score_file, receipt_a, receipt_b, line, window, approved, candidate):
    """Side-by-side comparison of two receipt materials over one score snapshot."""
    first = examine(score_file, receipt_a, line, window, approved, candidate)
    second = examine(score_file, receipt_b, line, window, approved, candidate)

    def index(report):
        return {(item['address']['camera'], item['address']['frame']): item
                for item in report['frames']}

    left, right = index(first), index(second)
    differences = []
    for key in sorted(set(left) | set(right), key=lambda pair: (pair[0], pair[1])):
        x, y = left.get(key), right.get(key)
        if x is None or y is None:
            differences.append({'address': (x or y)['address'],
                                'material_a': None if x is None else _material_frame(x),
                                'material_b': None if y is None else _material_frame(y)})
        elif x['status'] != y['status'] or x['verdict'] != y['verdict'] or x['reasons'] != y['reasons']:
            differences.append({'address': x['address'],
                                'material_a': _material_frame(x),
                                'material_b': _material_frame(y)})

    weather_comparison = []
    for weather in first['weather_order']:
        ca, cb = first['weather_report'][weather], second['weather_report'][weather]
        weather_comparison.append({
            'weather': weather,
            'material_a': {name: ca[name] for name in ('paired_count', 'agreed_count', 'improved_count',
                                                      'regressed_count', 'pending_count', 'adoptable')},
            'material_b': {name: cb[name] for name in ('paired_count', 'agreed_count', 'improved_count',
                                                       'regressed_count', 'pending_count', 'adoptable')},
        })

    return {
        'line': first['line'],
        'window': first['window'],
        'versions': first['versions'],
        'score_file': str(score_file),
        'receipt_materials': [str(receipt_a), str(receipt_b)],
        'same_alert_marginals': first['marginals'] == second['marginals'],
        'same_receipt_counts': first['receipt_count'] == second['receipt_count'],
        'headline_counts': {'material_a': {'marginals': first['marginals'],
                                           'receipt_count': first['receipt_count']},
                            'material_b': {'marginals': second['marginals'],
                                           'receipt_count': second['receipt_count']}},
        'scope_a': first['scope'],
        'scope_b': second['scope'],
        'weather_comparison': weather_comparison,
        'frame_differences': differences,
        'material_a_report': first,
        'material_b_report': second,
    }


def _material_frame(finding):
    return {'status': finding['status'], 'relation': finding['relation'],
            'weather': finding['weather'], 'pair_confirmed': finding['pair_confirmed'],
            'agreement': finding['agreement'], 'verdict': finding['verdict'],
            'reasons': finding['reasons']}
