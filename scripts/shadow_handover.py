#!/usr/bin/env python3
"""Reproducible shadow handover drill for the Yamaguchi pass console.

Drives the installed CLI entry point (``python -m passwatch``) in separate
processes, so every stateful step below is a fresh program restart against the
same ``--workdir`` archive.  Writes a Markdown transcript to
``docs/shadow-handover-transcript.md`` and prints a short console summary.

Run from the repository root:

    python3 scripts/shadow_handover.py
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'src'
FIX = ROOT / 'fixtures'
WD_A = ROOT / 'state' / 'handover'          # Strategy A: partial early issue
WD_B = ROOT / 'state' / 'complete-shift'    # Strategy B archive: wait for complete
TRANSCRIPT = ROOT / 'docs' / 'shadow-handover-transcript.md'

SCORES = FIX / 'shadow-scores.csv'
AGREEMENT = FIX / 'shadow-agreement.jsonl'
REGRESSIONS = FIX / 'shadow-regressions.jsonl'
COMPLETE_SCORES = FIX / 'shadow-complete-scores.csv'
COMPLETE = FIX / 'shadow-complete.jsonl'

# Relative paths shown in the transcript / used by subprocesses (cwd=ROOT).
SCORES_ARG = 'fixtures/shadow-scores.csv'
AGREEMENT_ARG = 'fixtures/shadow-agreement.jsonl'
REGRESSIONS_ARG = 'fixtures/shadow-regressions.jsonl'
COMPLETE_SCORES_ARG = 'fixtures/shadow-complete-scores.csv'
COMPLETE_ARG = 'fixtures/shadow-complete.jsonl'

COMMON = ['pass', 'shift-shadow', 'stable', 'trial']

ENV = os.environ.copy()
ENV['PYTHONPATH'] = str(SRC)
ENV['PYTHONUNBUFFERED'] = '1'


class Transcript:
    def __init__(self) -> None:
        self.parts: list[str] = []

    def section(self, title: str) -> None:
        self.parts.append(f'\n---\n\n## {title}\n')

    def text(self, body: str) -> None:
        self.parts.append(body.rstrip() + '\n')

    def command(self, argv: list[str], workdir: Path | None = None,
                expect_failure: bool = False) -> tuple[subprocess.CompletedProcess, dict | None]:
        cmd = [sys.executable, '-m', 'passwatch']
        if workdir is not None:
            cmd += ['--workdir', str(workdir.relative_to(ROOT)) if workdir.is_relative_to(ROOT)
                    else str(workdir)]
        cmd += argv
        proc = subprocess.run(cmd, cwd=ROOT, env=ENV, text=True,
                              capture_output=True, timeout=120)
        shown = ' '.join(shlex.quote(part) for part in cmd)
        self.parts.append(f'\n### `{shown}`\n')
        if expect_failure or proc.returncode != 0:
            self.parts.append(f'_exit code {proc.returncode}_\n')
        data = None
        if proc.stdout.strip():
            try:
                data = json.loads(proc.stdout)
                pretty = json.dumps(data, ensure_ascii=False, indent=2)
                if len(pretty.splitlines()) <= 120:
                    self.parts.append('```json\n' + pretty + '\n```\n')
                else:
                    self.parts.append(
                        f'_原始 JSON 约 {len(pretty.splitlines())} 行，下方为从同一响应渲染的结构化摘要；'
                        f'可直接重跑该命令查看完整 JSON。_\n')
            except json.JSONDecodeError:
                self.parts.append('```\n' + proc.stdout.strip() + '\n```\n')
        if proc.stderr.strip():
            self.parts.append('```stderr\n' + proc.stderr.strip() + '\n```\n')
        return proc, data

    def write(self) -> None:
        TRANSCRIPT.write_text('# 山口相机影子复查 · 交接班演练记录\n\n'
                              '本记录由 `scripts/shadow_handover.py` 调用真实 CLI 生成；'
                              '每条命令都是独立进程，`--workdir` 下的 sqlite 档案跨进程持久。\n'
                              + ''.join(self.parts), encoding='utf-8')


def compact_review(data: dict) -> str:
    lines = [
        f"告警计数（旧 shadow-review 口径，两份来件完全相同）："
        f"receipt_count={data['receipt_count']}，blind_receipt_count={data['blind_receipt_count']}，"
        f"threshold={data['threshold']}",
        '',
        '| 天气 | stable 帧/告警 | trial 帧/告警 | 判定一致 | 改善 | 退化 | 待核 | 可采用试验版 |',
        '|---|---|---|---|---|---|---|---|',
    ]
    for weather in data['weather_order']:
        cell = data['weather_report'][weather]
        sc = cell['counts'].get('stable', {})
        tc = cell['counts'].get('trial', {})
        lines.append(
            f"| {weather} | {sc.get('frames')}/{sc.get('alerts')} | "
            f"{tc.get('frames')}/{tc.get('alerts')} | {cell['agreed_count']} | "
            f"{cell['improved_count']} | {cell['regressed_count']} | {cell['pending_count']} | "
            f"{'是' if cell['adoptable'] else '否'} |")
    lines += ['', f"**本班可签发范围 scope = {data['scope']}**", '']
    lines.append('逐图结论（以 `line/window/camera/frame` 定位）：')
    for finding in data['frames']:
        addr = finding['address']
        loc = f"{addr['line']}/{addr['window']} {addr['camera']}#{addr['frame']}（{finding['weather']}）"
        vs = finding['versions']
        ss = vs['stable']['score'] if vs.get('stable') else None
        ts = vs['trial']['score'] if vs.get('trial') else None
        if finding['status'] == 'agreed':
            decision = finding['agreement']['decision']
            lines.append(f"- `{loc}`：**判定一致**（{decision}；stable={ss}，trial={ts}）"
                         f"——一致只是比较结果，不代表两者都判对。")
        elif finding['status'] in ('improved', 'regressed'):
            verdict = finding['verdict']
            truth = '有阻障' if verdict['obstruction'] else '无阻障'
            votes = '；'.join(f"{v['account']}@{v['desk']}={('有' if v['obstruction'] else '无')}"
                              for v in verdict['votes'])
            label = '改善' if finding['status'] == 'improved' else '退化（已证实）'
            lines.append(f"- `{loc}`：**{label}**（stable={ss} 告警={vs['stable']['alert']}，"
                         f"trial={ts} 告警={vs['trial']['alert']}）；独立盲裁结论：{truth}，"
                         f"正确版本={verdict['correct_version']}；"
                         f"{verdict['account_count']} 账号/{verdict['desk_count']} 台：{votes}。")
        else:
            reasons = '；'.join(r['message'] for r in finding['reasons'])
            excluded = finding['audit'].get('excluded', [])
            extra = ''
            if excluded:
                extra = '；排除来件：' + '、'.join(
                    f"{e['account']}@{e['desk']}（{e['reason']}）" for e in excluded)
            lines.append(f"- `{loc}`：**待核**（stable={ss}，trial={ts}）——{reasons}{extra}。")
    if data.get('blocked'):
        lines += ['', '未纳入签发范围的天气及原因：']
        for block in data['blocked']:
            frames = '、'.join(f"{f['camera']}#{f['frame']}" for f in block['pending_frames']
                               + block['regressed_frames'])
            lines.append(f"- {block['weather']}：{block['reason']}（帧：{frames}）")
    return '\n'.join(lines)


def compact_publish(data: dict) -> str:
    message = data['message']
    brief = message['briefing']
    lines = [
        f"公告键：`{message['notice']}`（线路 {message['line']}，"
        f"reference={message['reference']}，observed={message['observed']}，action={message['action']}）",
        f"签发天气范围 issued_scope = {brief.get('issued_scope')}",
        f"继续原规程的天气 insufficient_support = {brief.get('insufficient_support')}",
        f"逐图汇总 summary = {brief.get('summary')}",
        '',
        '入队队列（发布时同线路在岗队伍）：',
    ]
    for row in data['queue']:
        lines.append(f"- team={row['team']} item={row['item']} notice={row['notice']} "
                     f"enqueued_at(revision)={row['enqueued_at']} delivered_at={row['delivered_at']} "
                     f"pending={row['pending']}")
    return '\n'.join(lines)


def compact_compare(data: dict) -> str:
    lines = [
        f"两份材料告警计数相同：{data['same_alert_marginals']}；来件条数相同：{data['same_receipt_counts']}",
        f"材料 A（agreement）scope = {data['scope_a']}",
        f"材料 B（regressions）scope = {data['scope_b']}",
        '',
        '逐图结论发生变化的抓拍：',
    ]
    for diff in data['frame_differences']:
        addr = diff['address']
        a, b = diff['material_a'], diff['material_b']
        lines.append(f"- {addr['camera']}#{addr['frame']}：agreement 材料 → {a['status']}"
                     + (f"（盲裁 truth={a['verdict']['obstruction']}）" if a.get('verdict') else '')
                     + f"；regressions 材料 → {b['status']}"
                     + (f"（盲裁 truth={b['verdict']['obstruction']}）" if b.get('verdict') else '')
                     + '。')
    return '\n'.join(lines)


def main() -> int:
    for wd in (WD_A, WD_B):
        if wd.exists():
            shutil.rmtree(wd)
    tr = Transcript()

    tr.section('0. 旧的常规 demo 仍然可用')
    _, demo_data = tr.command(['demo'])
    if demo_data is not None:
        received = demo_data.get('received', {})
        tr.text(f"demo 载入窗口 {demo_data.get('loaded')} 个；"
                f"crew-blue 领取 notice={received.get('message', {}).get('notice')}，"
                f"available={received.get('available')}。")

    tr.section('1. 同一批评分 × 两份同计数来件的逐图对照')
    _, agree = tr.command(['shadow-review', SCORES_ARG, AGREEMENT_ARG, *COMMON])
    if agree:
        tr.text('### 1a. shadow-scores + shadow-agreement\n\n' + compact_review(agree))
    _, regress = tr.command(['shadow-review', SCORES_ARG, REGRESSIONS_ARG, *COMMON])
    if regress:
        tr.text('### 1b. shadow-scores + shadow-regressions\n\n' + compact_review(regress))
    _, compare = tr.command(['shadow-compare', SCORES_ARG, AGREEMENT_ARG, REGRESSIONS_ARG, *COMMON])
    if compare:
        tr.text('### 1c. shadow-compare 对照\n\n' + compact_compare(compare))

    tr.section('2. 策略 A（工作台落实）：首次材料先签发已过核范围，雪岗继续原规程')
    tr.text('队伍 `crew-dawn` 先在晴天入队；另设 `crew-fog`（雾岗）与 `crew-snow`（雪岗）观察谁能领。')
    tr.command(['assign', 'crew-dawn', 'pass', 'clear'], workdir=WD_A)
    tr.command(['assign', 'crew-fog', 'pass', 'fog'], workdir=WD_A)
    tr.command(['assign', 'crew-snow', 'pass', 'snow'], workdir=WD_A)

    _, issued = tr.command(['shadow-publish', SCORES_ARG, AGREEMENT_ARG, *COMMON], workdir=WD_A)
    if issued:
        tr.text('### 2a. 实际签发（首次材料 = agreement）\n\n' + compact_publish(issued))
        notice = issued['message']['notice']
    else:
        raise RuntimeError('shadow-publish with agreement failed')

    _, active = tr.command(['active', 'pass'], workdir=WD_A)
    if active:
        tr.text(f"回读 active(pass)：notice={active['notice']}，"
                f"issued_scope={active['briefing'].get('issued_scope')}，"
                f"insufficient={active['briefing'].get('insufficient_support')}。")

    tr.text('### 2b. 晴天时队列回读（尚未领取）')
    tr.command(['agenda', 'crew-dawn'], workdir=WD_A)

    tr.text('### 2c. 同路段改派雪岗，随后以新进程重启程序')
    tr.command(['assign', 'crew-dawn', 'pass', 'snow'], workdir=WD_A)
    _, agenda_snow = tr.command(['agenda', 'crew-dawn'], workdir=WD_A)
    if agenda_snow:
        duty = agenda_snow['duty']
        q = agenda_snow['queue'][0]
        tr.text(f"重启回读：duty={duty}；队列项 notice={q['notice']}，"
                f"delivered_at={q['delivered_at']}，pending={q['pending']}。")

    tr.text('### 2d. 雪岗领取试验公告 → 必须被范围检查拦下，且不得写成已送达')
    _, blocked = tr.command(['claim', 'crew-dawn'], workdir=WD_A)
    if blocked and not blocked.get('available'):
        b = blocked['blocked']
        tr.text(f"领取结果 available=false，blocked.code={b['code']}：{b['reason']}")
    _, agenda_after_block = tr.command(['agenda', 'crew-dawn'], workdir=WD_A)
    if agenda_after_block:
        q = agenda_after_block['queue'][0]
        tr.text(f"拦截后队列回读：delivered_at={q['delivered_at']}，pending={q['pending']}"
                f"（必须仍为 None / true）。")
    _, pending_recipients = tr.command(['recipients', notice], workdir=WD_A)
    if pending_recipients:
        tr.text('公告未送达名单：' + ', '.join(r['team'] for r in pending_recipients['pending']))

    tr.text('### 2e. 队伍回到许可天气（晴天）后领取原项，只记一次送达')
    tr.command(['assign', 'crew-dawn', 'pass', 'clear'], workdir=WD_A)
    _, received = tr.command(['claim', 'crew-dawn'], workdir=WD_A)
    if received and received.get('available'):
        d = received['dispatch']
        tr.text(f"领取成功：notice={received['message']['notice']}；"
                f"enqueued_at={d['enqueued_at']}，delivered_at={d['delivered_at']}（=当前在岗修订 3）。")
    tr.command(['claim', 'crew-dawn'], workdir=WD_A)
    _, final_agenda = tr.command(['agenda', 'crew-dawn'], workdir=WD_A)
    if final_agenda:
        q = final_agenda['queue'][0]
        tr.text(f"最终状态回读：队列仅 1 项，delivered_at={q['delivered_at']}，pending={q['pending']}；"
                f"重复领取返回 available=false（见上方命令输出）。")

    tr.text('### 2f. 其他岗台的领取观察')
    _, fog_received = tr.command(['claim', 'crew-fog'], workdir=WD_A)
    if fog_received and fog_received.get('available'):
        tr.text(f"crew-fog（雾岗，天气在签发范围）领取成功，delivered_at="
                f"{fog_received['dispatch']['delivered_at']}。")
    _, snow_blocked = tr.command(['claim', 'crew-snow'], workdir=WD_A)
    if snow_blocked and snow_blocked.get('blocked'):
        tr.text(f"crew-snow（仍在雪岗）领取被拦：{snow_blocked['blocked']['code']}。")
    _, recipients = tr.command(['recipients', notice], workdir=WD_A)
    if recipients:
        tr.text('最终未送达名单：' + (', '.join(r['team'] for r in recipients['pending']) or '（空）'))

    tr.text('### 2g. 同班晚到的完整复核快照：只读复核 + 试图扩大已签键（必须被拒）')
    _, complete_review = tr.command(['shadow-review', COMPLETE_SCORES_ARG, COMPLETE_ARG, *COMMON])
    if complete_review:
        tr.text('完整快照逐图结论摘要：\n\n' + compact_review(complete_review))
    tr.command(['shadow-publish', COMPLETE_SCORES_ARG, COMPLETE_ARG, *COMMON],
               workdir=WD_A, expect_failure=True)
    tr.text('同一 `line/window` 的试验公告键已在本班签发且内容不可变；完整快照整体替代初版输入后，'
            '也不能在这个班次扩大已签发范围（CLI 以 exit code 2 返回 different contents）。')

    tr.section('3. 策略 B 对照档案：等完整复核补齐后，本班一次性签发范围完整的公告')
    tr.text('在隔离调度站档案 `state/complete-shift` 中，雪岗队伍 `crew-snow2` 先在岗，'
            '直接用完整快照签发并领取，验证完整材料下雪天可进入范围。')
    tr.command(['assign', 'crew-snow2', 'pass', 'snow'], workdir=WD_B)
    _, issued_b = tr.command(['shadow-publish', COMPLETE_SCORES_ARG, COMPLETE_ARG, *COMMON],
                             workdir=WD_B)
    if issued_b:
        tr.text('### 3a. 完整范围签发\n\n' + compact_publish(issued_b))
    tr.command(['active', 'pass'], workdir=WD_B)
    _, snow_received = tr.command(['claim', 'crew-snow2'], workdir=WD_B)
    if snow_received and snow_received.get('available'):
        d = snow_received['dispatch']
        tr.text(f"雪岗队伍领取成功：scope={snow_received['message']['briefing']['issued_scope']}，"
                f"delivered_at={d['delivered_at']}。")
    tr.command(['agenda', 'crew-snow2'], workdir=WD_B)
    tr.command(['claim', 'crew-snow2'], workdir=WD_B)

    tr.write()
    print(f'transcript written: {TRANSCRIPT}')
    print(f'strategy A workdir : {WD_A}')
    print(f'strategy B workdir : {WD_B}')
    if agree and regress and compare and issued and received and snow_received:
        print('drill completed: two materials compared, partial issue pinned, '
              'scope-gated transfer/claim/readback observed, complete snapshot reviewed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
