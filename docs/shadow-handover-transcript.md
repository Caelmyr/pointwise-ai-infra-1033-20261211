# 山口相机影子复查 · 交接班演练记录

本记录由 `scripts/shadow_handover.py` 调用真实 CLI 生成；每条命令都是独立进程，`--workdir` 下的 sqlite 档案跨进程持久。

---

## 0. 旧的常规 demo 仍然可用

### `/usr/bin/python3 -m passwatch demo`
```json
{
  "loaded": 3,
  "published": {
    "message": {
      "action": "inspect-filters",
      "briefing": {
        "aggregate_delta": "0",
        "current_rate": "5/12",
        "insufficient_support": [],
        "line": "pass",
        "min_negative_examples": 2,
        "observed": "last-shift",
        "on_paired_support": {
          "current": "5/12",
          "previous": "5/12"
        },
        "paired_support": [
          "clear",
          "fog"
        ],
        "previous_rate": "5/12",
        "reference": "reference",
        "weather": [
          {
            "after_false_alarm_rate": "1/4",
            "after_negatives": 8,
            "before_false_alarm_rate": "1/4",
            "before_negatives": 8,
            "paired_support": true,
            "weather": "clear"
          },
          {
            "after_false_alarm_rate": "3/4",
            "after_negatives": 4,
            "before_false_alarm_rate": "3/4",
            "before_negatives": 4,
            "paired_support": true,
            "weather": "fog"
          }
        ]
      },
      "line": "pass",
      "notice": "morning-check",
      "observed": "last-shift",
      "reference": "reference"
    },
    "queue": [
      {
        "delivered_at": null,
        "enqueued_at": 1,
        "item": 1,
        "line": "pass",
        "notice": "morning-check",
        "pending": true,
        "team": "crew-blue"
      }
    ]
  },
  "received": {
    "available": true,
    "dispatch": {
      "delivered_at": 1,
      "enqueued_at": 1,
      "item": 1,
      "line": "pass",
      "notice": "morning-check",
      "pending": false,
      "team": "crew-blue"
    },
    "message": {
      "action": "inspect-filters",
      "briefing": {
        "aggregate_delta": "0",
        "current_rate": "5/12",
        "insufficient_support": [],
        "line": "pass",
        "min_negative_examples": 2,
        "observed": "last-shift",
        "on_paired_support": {
          "current": "5/12",
          "previous": "5/12"
        },
        "paired_support": [
          "clear",
          "fog"
        ],
        "previous_rate": "5/12",
        "reference": "reference",
        "weather": [
          {
            "after_false_alarm_rate": "1/4",
            "after_negatives": 8,
            "before_false_alarm_rate": "1/4",
            "before_negatives": 8,
            "paired_support": true,
            "weather": "clear"
          },
          {
            "after_false_alarm_rate": "3/4",
            "after_negatives": 4,
            "before_false_alarm_rate": "3/4",
            "before_negatives": 4,
            "paired_support": true,
            "weather": "fog"
          }
        ]
      },
      "line": "pass",
      "notice": "morning-check",
      "observed": "last-shift",
      "reference": "reference"
    }
  }
}
```
demo 载入窗口 3 个；crew-blue 领取 notice=morning-check，available=True。

---

## 1. 同一批评分 × 两份同计数来件的逐图对照

### `/usr/bin/python3 -m passwatch shadow-review fixtures/shadow-scores.csv fixtures/shadow-agreement.jsonl pass shift-shadow stable trial`
_原始 JSON 约 1915 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
### 1a. shadow-scores + shadow-agreement

告警计数（旧 shadow-review 口径，两份来件完全相同）：receipt_count=25，blind_receipt_count=24，threshold=50

| 天气 | stable 帧/告警 | trial 帧/告警 | 判定一致 | 改善 | 退化 | 待核 | 可采用试验版 |
|---|---|---|---|---|---|---|---|
| clear | 3/1 | 3/1 | 1 | 2 | 0 | 0 | 是 |
| fog | 4/2 | 4/2 | 0 | 4 | 0 | 0 | 是 |
| rain | 1/0 | 1/0 | 1 | 0 | 0 | 0 | 是 |
| snow | 6/3 | 5/2 | 1 | 0 | 0 | 5 | 否 |

**本班可签发范围 scope = ['clear', 'fog', 'rain']**

逐图结论（以 `line/window/camera/frame` 定位）：
- `pass/shift-shadow east#1（clear）`：**改善**（stable=82 告警=True，trial=14 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow east#3（clear）`：**判定一致**（clear；stable=33，trial=49）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow east#11（fog）`：**改善**（stable=75 告警=True，trial=49 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow east#13（fog）`：**改善**（stable=23 告警=False，trial=50 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow east#21（snow）`：**待核**（stable=92，trial=22）——资格合格的盲裁对是否存在阻障给出冲突结论，保留待核；排除来件：backup@field（来件摘要与待核图像摘要不同，是同地址的另一张图）。
- `pass/shift-shadow east#23（snow）`：**待核**（stable=85，trial=None）——缺少试验版评分行，两版未同时到齐，无法比较同图判定。
- `pass/shift-shadow east#25（snow）`：**待核**（stable=49，trial=50）——合格盲裁只来自同一个审阅台，不满足至少两个不同审阅台；排除来件：mina@field（来件不是盲裁（blind=false），不能作为盲裁结论）。
- `pass/shift-shadow east#31（rain）`：**判定一致**（clear；stable=17，trial=29）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow west#2（clear）`：**改善**（stable=17 告警=False，trial=89 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow west#12（fog）`：**改善**（stable=83 告警=True，trial=35 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow west#14（fog）`：**改善**（stable=25 告警=False，trial=92 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow west#22（snow）`：**待核**（stable=10，trial=89）——同地址两版图像摘要不一致，无法确认是同一张抓拍。
- `pass/shift-shadow west#24（snow）`：**判定一致**（clear；stable=13，trial=11）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow west#26（snow）`：**待核**（stable=70，trial=30）——合格盲裁只来自同一个账号，不满足至少两个不同账号；排除来件：mina@field（来件摘要与待核图像摘要不同，是同地址的另一张图）、mina@vision（来件来自模型产出方台站，模型产出方来件无效）。

未纳入签发范围的天气及原因：
- snow：5 帧待核，本班该天气继续沿用原规程（帧：east#21、east#23、east#25、west#22、west#26）

### `/usr/bin/python3 -m passwatch shadow-review fixtures/shadow-scores.csv fixtures/shadow-regressions.jsonl pass shift-shadow stable trial`
_原始 JSON 约 1935 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
### 1b. shadow-scores + shadow-regressions

告警计数（旧 shadow-review 口径，两份来件完全相同）：receipt_count=25，blind_receipt_count=24，threshold=50

| 天气 | stable 帧/告警 | trial 帧/告警 | 判定一致 | 改善 | 退化 | 待核 | 可采用试验版 |
|---|---|---|---|---|---|---|---|
| clear | 3/1 | 3/1 | 1 | 2 | 0 | 0 | 是 |
| fog | 4/2 | 4/2 | 0 | 2 | 2 | 0 | 否 |
| rain | 1/0 | 1/0 | 1 | 0 | 0 | 0 | 是 |
| snow | 6/3 | 5/2 | 1 | 0 | 0 | 5 | 否 |

**本班可签发范围 scope = ['clear', 'rain']**

逐图结论（以 `line/window/camera/frame` 定位）：
- `pass/shift-shadow east#1（clear）`：**改善**（stable=82 告警=True，trial=14 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow east#3（clear）`：**判定一致**（clear；stable=33，trial=49）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow east#11（fog）`：**退化（已证实）**（stable=75 告警=True，trial=49 告警=False）；独立盲裁结论：有阻障，正确版本=stable；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow east#13（fog）`：**退化（已证实）**（stable=23 告警=False，trial=50 告警=True）；独立盲裁结论：无阻障，正确版本=stable；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow east#21（snow）`：**待核**（stable=92，trial=22）——资格合格的盲裁对是否存在阻障给出冲突结论，保留待核；排除来件：backup@field（来件摘要与待核图像摘要不同，是同地址的另一张图）。
- `pass/shift-shadow east#23（snow）`：**待核**（stable=85，trial=None）——缺少试验版评分行，两版未同时到齐，无法比较同图判定。
- `pass/shift-shadow east#25（snow）`：**待核**（stable=49，trial=50）——合格盲裁只来自同一个审阅台，不满足至少两个不同审阅台；排除来件：mina@field（来件不是盲裁（blind=false），不能作为盲裁结论）。
- `pass/shift-shadow east#31（rain）`：**判定一致**（clear；stable=17，trial=29）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow west#2（clear）`：**改善**（stable=17 告警=False，trial=89 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow west#12（fog）`：**改善**（stable=83 告警=True，trial=35 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow west#14（fog）`：**改善**（stable=25 告警=False，trial=92 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow west#22（snow）`：**待核**（stable=10，trial=89）——同地址两版图像摘要不一致，无法确认是同一张抓拍。
- `pass/shift-shadow west#24（snow）`：**判定一致**（clear；stable=13，trial=11）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow west#26（snow）`：**待核**（stable=70，trial=30）——合格盲裁只来自同一个账号，不满足至少两个不同账号；排除来件：mina@field（来件摘要与待核图像摘要不同，是同地址的另一张图）、mina@vision（来件来自模型产出方台站，模型产出方来件无效）。

未纳入签发范围的天气及原因：
- fog：2 帧已证实退化，本班该天气继续沿用原规程（帧：east#11、east#13）
- snow：5 帧待核，本班该天气继续沿用原规程（帧：east#21、east#23、east#25、west#22、west#26）

### `/usr/bin/python3 -m passwatch shadow-compare fixtures/shadow-scores.csv fixtures/shadow-agreement.jsonl fixtures/shadow-regressions.jsonl pass shift-shadow stable trial`
_原始 JSON 约 4222 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
### 1c. shadow-compare 对照

两份材料告警计数相同：True；来件条数相同：True
材料 A（agreement）scope = ['clear', 'fog', 'rain']
材料 B（regressions）scope = ['clear', 'rain']

逐图结论发生变化的抓拍：
- east#11：agreement 材料 → improved（盲裁 truth=False）；regressions 材料 → regressed（盲裁 truth=True）。
- east#13：agreement 材料 → improved（盲裁 truth=True）；regressions 材料 → regressed（盲裁 truth=False）。

---

## 2. 策略 A（工作台落实）：首次材料先签发已过核范围，雪岗继续原规程
队伍 `crew-dawn` 先在晴天入队；另设 `crew-fog`（雾岗）与 `crew-snow`（雪岗）观察谁能领。

### `/usr/bin/python3 -m passwatch --workdir state/handover assign crew-dawn pass clear`
```json
{
  "line": "pass",
  "revision": 1,
  "team": "crew-dawn",
  "weather": "clear"
}
```

### `/usr/bin/python3 -m passwatch --workdir state/handover assign crew-fog pass fog`
```json
{
  "line": "pass",
  "revision": 1,
  "team": "crew-fog",
  "weather": "fog"
}
```

### `/usr/bin/python3 -m passwatch --workdir state/handover assign crew-snow pass snow`
```json
{
  "line": "pass",
  "revision": 1,
  "team": "crew-snow",
  "weather": "snow"
}
```

### `/usr/bin/python3 -m passwatch --workdir state/handover shadow-publish fixtures/shadow-scores.csv fixtures/shadow-agreement.jsonl pass shift-shadow stable trial`
_原始 JSON 约 1969 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
### 2a. 实际签发（首次材料 = agreement）

公告键：`trial-06683122c652a052ae82ea73`（线路 pass，reference=stable，observed=trial，action=maintain）
签发天气范围 issued_scope = ['clear', 'fog', 'rain']
继续原规程的天气 insufficient_support = ['snow']
逐图汇总 summary = {'agreed': 3, 'frames': 14, 'improved': 6, 'pending': 5, 'regressed': 0}

入队队列（发布时同线路在岗队伍）：
- team=crew-dawn item=1 notice=trial-06683122c652a052ae82ea73 enqueued_at(revision)=1 delivered_at=None pending=True
- team=crew-fog item=2 notice=trial-06683122c652a052ae82ea73 enqueued_at(revision)=1 delivered_at=None pending=True
- team=crew-snow item=3 notice=trial-06683122c652a052ae82ea73 enqueued_at(revision)=1 delivered_at=None pending=True

### `/usr/bin/python3 -m passwatch --workdir state/handover active pass`
_原始 JSON 约 1938 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
回读 active(pass)：notice=trial-06683122c652a052ae82ea73，issued_scope=['clear', 'fog', 'rain']，insufficient=['snow']。
### 2b. 晴天时队列回读（尚未领取）

### `/usr/bin/python3 -m passwatch --workdir state/handover agenda crew-dawn`
```json
{
  "duty": {
    "line": "pass",
    "revision": 1,
    "team": "crew-dawn",
    "weather": "clear"
  },
  "queue": [
    {
      "delivered_at": null,
      "enqueued_at": 1,
      "item": 1,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": true,
      "team": "crew-dawn"
    }
  ]
}
```
### 2c. 同路段改派雪岗，随后以新进程重启程序

### `/usr/bin/python3 -m passwatch --workdir state/handover assign crew-dawn pass snow`
```json
{
  "line": "pass",
  "revision": 2,
  "team": "crew-dawn",
  "weather": "snow"
}
```

### `/usr/bin/python3 -m passwatch --workdir state/handover agenda crew-dawn`
```json
{
  "duty": {
    "line": "pass",
    "revision": 2,
    "team": "crew-dawn",
    "weather": "snow"
  },
  "queue": [
    {
      "delivered_at": null,
      "enqueued_at": 1,
      "item": 1,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": true,
      "team": "crew-dawn"
    }
  ]
}
```
重启回读：duty={'line': 'pass', 'revision': 2, 'team': 'crew-dawn', 'weather': 'snow'}；队列项 notice=trial-06683122c652a052ae82ea73，delivered_at=None，pending=True。
### 2d. 雪岗领取试验公告 → 必须被范围检查拦下，且不得写成已送达

### `/usr/bin/python3 -m passwatch --workdir state/handover claim crew-dawn`
```json
{
  "available": false,
  "blocked": {
    "code": "weather_out_of_scope",
    "issued_scope": [
      "clear",
      "fog",
      "rain"
    ],
    "line": "pass",
    "notice": "trial-06683122c652a052ae82ea73",
    "queue_item": {
      "delivered_at": null,
      "enqueued_at": 1,
      "item": 1,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": true,
      "team": "crew-dawn"
    },
    "reason": "当前在岗 pass/snow 不在公告 trial-06683122c652a052ae82ea73 已签发天气范围 ['clear', 'fog', 'rain'] 内；该通知不可领，队列保持未送达",
    "revision": 2,
    "team": "crew-dawn",
    "weather": "snow"
  },
  "delivered": false
}
```
领取结果 available=false，blocked.code=weather_out_of_scope：当前在岗 pass/snow 不在公告 trial-06683122c652a052ae82ea73 已签发天气范围 ['clear', 'fog', 'rain'] 内；该通知不可领，队列保持未送达

### `/usr/bin/python3 -m passwatch --workdir state/handover agenda crew-dawn`
```json
{
  "duty": {
    "line": "pass",
    "revision": 2,
    "team": "crew-dawn",
    "weather": "snow"
  },
  "queue": [
    {
      "delivered_at": null,
      "enqueued_at": 1,
      "item": 1,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": true,
      "team": "crew-dawn"
    }
  ]
}
```
拦截后队列回读：delivered_at=None，pending=True（必须仍为 None / true）。

### `/usr/bin/python3 -m passwatch --workdir state/handover recipients trial-06683122c652a052ae82ea73`
```json
{
  "line": "pass",
  "pending": [
    {
      "delivered_at": null,
      "enqueued_at": 1,
      "item": 1,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": true,
      "team": "crew-dawn"
    },
    {
      "delivered_at": null,
      "enqueued_at": 1,
      "item": 2,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": true,
      "team": "crew-fog"
    },
    {
      "delivered_at": null,
      "enqueued_at": 1,
      "item": 3,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": true,
      "team": "crew-snow"
    }
  ]
}
```
公告未送达名单：crew-dawn, crew-fog, crew-snow
### 2e. 队伍回到许可天气（晴天）后领取原项，只记一次送达

### `/usr/bin/python3 -m passwatch --workdir state/handover assign crew-dawn pass clear`
```json
{
  "line": "pass",
  "revision": 3,
  "team": "crew-dawn",
  "weather": "clear"
}
```

### `/usr/bin/python3 -m passwatch --workdir state/handover claim crew-dawn`
_原始 JSON 约 1950 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
领取成功：notice=trial-06683122c652a052ae82ea73；enqueued_at=1，delivered_at=3（=当前在岗修订 3）。

### `/usr/bin/python3 -m passwatch --workdir state/handover claim crew-dawn`
```json
{
  "available": false
}
```

### `/usr/bin/python3 -m passwatch --workdir state/handover agenda crew-dawn`
```json
{
  "duty": {
    "line": "pass",
    "revision": 3,
    "team": "crew-dawn",
    "weather": "clear"
  },
  "queue": [
    {
      "delivered_at": 3,
      "enqueued_at": 1,
      "item": 1,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": false,
      "team": "crew-dawn"
    }
  ]
}
```
最终状态回读：队列仅 1 项，delivered_at=3，pending=False；重复领取返回 available=false（见上方命令输出）。
### 2f. 其他岗台的领取观察

### `/usr/bin/python3 -m passwatch --workdir state/handover claim crew-fog`
_原始 JSON 约 1950 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
crew-fog（雾岗，天气在签发范围）领取成功，delivered_at=1。

### `/usr/bin/python3 -m passwatch --workdir state/handover claim crew-snow`
```json
{
  "available": false,
  "blocked": {
    "code": "weather_out_of_scope",
    "issued_scope": [
      "clear",
      "fog",
      "rain"
    ],
    "line": "pass",
    "notice": "trial-06683122c652a052ae82ea73",
    "queue_item": {
      "delivered_at": null,
      "enqueued_at": 1,
      "item": 3,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": true,
      "team": "crew-snow"
    },
    "reason": "当前在岗 pass/snow 不在公告 trial-06683122c652a052ae82ea73 已签发天气范围 ['clear', 'fog', 'rain'] 内；该通知不可领，队列保持未送达",
    "revision": 1,
    "team": "crew-snow",
    "weather": "snow"
  },
  "delivered": false
}
```
crew-snow（仍在雪岗）领取被拦：weather_out_of_scope。

### `/usr/bin/python3 -m passwatch --workdir state/handover recipients trial-06683122c652a052ae82ea73`
```json
{
  "line": "pass",
  "pending": [
    {
      "delivered_at": null,
      "enqueued_at": 1,
      "item": 3,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": true,
      "team": "crew-snow"
    }
  ]
}
```
最终未送达名单：crew-snow
### 2g. 同班晚到的完整复核快照：只读复核 + 试图扩大已签键（必须被拒）

### `/usr/bin/python3 -m passwatch shadow-review fixtures/shadow-complete-scores.csv fixtures/shadow-complete.jsonl pass shift-shadow stable trial`
_原始 JSON 约 1989 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
完整快照逐图结论摘要：

告警计数（旧 shadow-review 口径，两份来件完全相同）：receipt_count=21，blind_receipt_count=21，threshold=50

| 天气 | stable 帧/告警 | trial 帧/告警 | 判定一致 | 改善 | 退化 | 待核 | 可采用试验版 |
|---|---|---|---|---|---|---|---|
| clear | 3/1 | 3/1 | 1 | 2 | 0 | 0 | 是 |
| fog | 4/2 | 4/2 | 0 | 4 | 0 | 0 | 是 |
| rain | 1/0 | 1/0 | 1 | 0 | 0 | 0 | 是 |
| snow | 6/3 | 6/3 | 2 | 4 | 0 | 0 | 是 |

**本班可签发范围 scope = ['clear', 'fog', 'rain', 'snow']**

逐图结论（以 `line/window/camera/frame` 定位）：
- `pass/shift-shadow east#1（clear）`：**改善**（stable=82 告警=True，trial=14 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow east#3（clear）`：**判定一致**（clear；stable=33，trial=49）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow east#11（fog）`：**改善**（stable=75 告警=True，trial=49 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow east#13（fog）`：**改善**（stable=23 告警=False，trial=50 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow east#21（snow）`：**改善**（stable=92 告警=True，trial=22 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow east#23（snow）`：**判定一致**（alert；stable=85，trial=85）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow east#25（snow）`：**改善**（stable=49 告警=False，trial=50 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow east#31（rain）`：**判定一致**（clear；stable=17，trial=29）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow west#2（clear）`：**改善**（stable=17 告警=False，trial=89 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow west#12（fog）`：**改善**（stable=83 告警=True，trial=35 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。
- `pass/shift-shadow west#14（fog）`：**改善**（stable=25 告警=False，trial=92 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow west#22（snow）`：**改善**（stable=10 告警=False，trial=89 告警=True）；独立盲裁结论：有阻障，正确版本=trial；2 账号/2 台：ada@dispatch=有；mina@field=有。
- `pass/shift-shadow west#24（snow）`：**判定一致**（clear；stable=13，trial=11）——一致只是比较结果，不代表两者都判对。
- `pass/shift-shadow west#26（snow）`：**改善**（stable=70 告警=True，trial=30 告警=False）；独立盲裁结论：无阻障，正确版本=trial；2 账号/2 台：ada@dispatch=无；mina@field=无。

### `/usr/bin/python3 -m passwatch --workdir state/handover shadow-publish fixtures/shadow-complete-scores.csv fixtures/shadow-complete.jsonl pass shift-shadow stable trial`
_exit code 2_
```stderr
{"error": "notice key already has different contents"}
```
同一 `line/window` 的试验公告键已在本班签发且内容不可变；完整快照整体替代初版输入后，也不能在这个班次扩大已签发范围（CLI 以 exit code 2 返回 different contents）。

---

## 3. 策略 B 对照档案：等完整复核补齐后，本班一次性签发范围完整的公告
在隔离调度站档案 `state/complete-shift` 中，雪岗队伍 `crew-snow2` 先在岗，直接用完整快照签发并领取，验证完整材料下雪天可进入范围。

### `/usr/bin/python3 -m passwatch --workdir state/complete-shift assign crew-snow2 pass snow`
```json
{
  "line": "pass",
  "revision": 1,
  "team": "crew-snow2",
  "weather": "snow"
}
```

### `/usr/bin/python3 -m passwatch --workdir state/complete-shift shadow-publish fixtures/shadow-complete-scores.csv fixtures/shadow-complete.jsonl pass shift-shadow stable trial`
_原始 JSON 约 2025 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
### 3a. 完整范围签发

公告键：`trial-06683122c652a052ae82ea73`（线路 pass，reference=stable，observed=trial，action=maintain）
签发天气范围 issued_scope = ['clear', 'fog', 'rain', 'snow']
继续原规程的天气 insufficient_support = []
逐图汇总 summary = {'agreed': 4, 'frames': 14, 'improved': 10, 'pending': 0, 'regressed': 0}

入队队列（发布时同线路在岗队伍）：
- team=crew-snow2 item=1 notice=trial-06683122c652a052ae82ea73 enqueued_at(revision)=1 delivered_at=None pending=True

### `/usr/bin/python3 -m passwatch --workdir state/complete-shift active pass`
_原始 JSON 约 2012 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_

### `/usr/bin/python3 -m passwatch --workdir state/complete-shift claim crew-snow2`
_原始 JSON 约 2024 行，下方为从同一响应渲染的结构化摘要；可直接重跑该命令查看完整 JSON。_
雪岗队伍领取成功：scope=['clear', 'fog', 'rain', 'snow']，delivered_at=1。

### `/usr/bin/python3 -m passwatch --workdir state/complete-shift agenda crew-snow2`
```json
{
  "duty": {
    "line": "pass",
    "revision": 1,
    "team": "crew-snow2",
    "weather": "snow"
  },
  "queue": [
    {
      "delivered_at": 1,
      "enqueued_at": 1,
      "item": 1,
      "line": "pass",
      "notice": "trial-06683122c652a052ae82ea73",
      "pending": false,
      "team": "crew-snow2"
    }
  ]
}
```

### `/usr/bin/python3 -m passwatch --workdir state/complete-shift claim crew-snow2`
```json
{
  "available": false
}
```
