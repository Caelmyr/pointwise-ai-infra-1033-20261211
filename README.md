# 山口巡检告警台

## 本地运行

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m passwatch demo
PYTHONPATH=src python3 -m passwatch bench --size 800
PYTHONPATH=src python3 -m passwatch fault-replay --attempts 12
```

## 同图影子复查

```sh
PYTHONPATH=src python3 -m passwatch shadow-review fixtures/shadow-scores.csv fixtures/shadow-agreement.jsonl pass shift-shadow stable trial
PYTHONPATH=src python3 -m passwatch shadow-review fixtures/shadow-scores.csv fixtures/shadow-regressions.jsonl pass shift-shadow stable trial
# 同一批评分、两份同计数来件的逐图对照（只列出结论发生变化的抓拍）
PYTHONPATH=src python3 -m passwatch shadow-compare fixtures/shadow-scores.csv \
  fixtures/shadow-agreement.jsonl fixtures/shadow-regressions.jsonl pass shift-shadow stable trial
# 同班晚到的完整复核快照（整体替代初版输入）
PYTHONPATH=src python3 -m passwatch shadow-review fixtures/shadow-complete-scores.csv fixtures/shadow-complete.jsonl pass shift-shadow stable trial
```

`shadow-review` 先保留旧口径的各版本、天气告警计数与来件条数（两份来件在 `shadow-scores.csv` 上这些数字完全相同），再按 `line,window,camera,frame` 定位抓拍做同图核验：

- 只有两版评分都在、且 `digest` 与 `weather` 一致才是可比较同图；缺版、摘要不符、天气不符的帧一律列入待核并给出理由。
- 延续 50 分起报障。每帧归入 `agreed`（两版判定一致，仅比较结果，不代表都判对）、`improved`（翻转且合格盲裁证明试验版判对）、`regressed`（翻转且合格盲裁证明试验版判错，即已证实退化）或 `pending`（待核）。
- 翻转帧只采纳同地址、同摘要的 `blind=true` 来件；需要至少两个不同账号和两个不同审阅台；模型产出方台站（与评分 `producer` 同名的 `desk`，如 `vision`）来件无效；`blind=false` 不计；完全相同的重送来件只保留一份；同地址但摘要不同的来件属于另一张图。
- 合格盲裁意见冲突、只有同台或同账号、两版无法确认同图时，帧保留待核。
- 每种天气给出改善/退化/一致/待核计数与逐帧理由；只有**有同图配对且无待核帧、无已证实退化**的天气才进入 `scope`，可采用试验版公告。

`shadow-publish` 消费同一组参数，按线路和窗口分配固定试验公告键（`trial-<sha256(line/window)[:24]>`），把完整逐图报告写入不可变公告内容，并把发布时同线路在岗队伍写入队列。每个键内容一经签发不可修改，也不能另取键签发第二份；用晚到的 `shadow-complete-*` 材料对同一 `line/window` 再次发布只会得到 `notice key already has different contents`。

工作台落实**先签已过核范围**的策略：首次 `shadow-agreement` 材料下 `scope=['clear','fog','rain']`，雪天 5 帧待核（冲突/缺版/摘要不符/同台/同账号各一），公告 `insufficient_support=['snow']`，雪岗继续原规程；随后即使完整复核补齐，也不能在本班扩大该键范围。完整快照本身可只读复核，其结果是 `scope=['clear','fog','rain','snow']`、10 改善 / 4 一致 / 0 待核。

领取时 `claim` 会独立核对队伍**当前在岗**路段与天气是否属于公告 `issued_scope`：不在范围返回 `available:false` 与 `blocked.code=weather_out_of_scope`，队列项保持 `delivered_at=null`；回到许可天气后可领取原项，只记一次送达（`delivered_at` 取当前在岗修订）。无待领项时仍返回 `{'available': false}`，旧常规公告（无 `issued_scope`）保持原有按线路领取行为。

一键演练（真实 CLI、每步独立进程即重启，生成 `docs/shadow-handover-transcript.md`）：

```sh
python3 scripts/shadow_handover.py
```

演练在隔离档案 `state/handover`（策略 A：晴天入队 → 改派雪岗 → 重启 → 被拦且未送达 → 回到晴天 → 领取一次 → 回读 → 雾岗可领/雪岗被拦 → 完整快照扩权被拒）与 `state/complete-shift`（策略 B 对照：完整材料一次性签发全范围，雪岗可领）中进行。`--workdir` 可为两个调度站隔离磁盘状态。`windows` 列出档案，`describe` 检查单窗口，`sweep` 查看不同门槛的天气覆盖。

## 既有公告调度

```sh
export PYTHONPATH=src
python3 -m passwatch ingest fixtures/mountain.csv
python3 -m passwatch assign crew-blue pass fog
python3 -m passwatch score pass reference last-shift
python3 -m passwatch publish morning pass reference last-shift
python3 -m passwatch agenda crew-blue
python3 -m passwatch claim crew-blue
python3 -m passwatch serve
```

`GET /routes` 提供调阅路径；HTTP 只读入口另有 `/weather-windows`、`/compare`、`/advisory`、`/patrol-agenda`。旧的常规 `demo`（`python3 -m passwatch demo`）保持不变并继续可用。

## 可选容器部署

```sh
docker compose up --build
```
