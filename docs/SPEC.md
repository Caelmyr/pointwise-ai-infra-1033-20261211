# 监控数据和用户操作

影子分数 CSV 列为 `line,window,camera,frame,digest,weather,version,producer,score`。`digest` 是小写 SHA-256 图像摘要。`score` 是 0 到 100 的整数，50 分起报障。`producer` 是负责该模型输出的台。

每行裁决 JSON 是 `line,window,camera,frame,digest,account,desk,blind,obstruction`。`desk` 与来源台使用同一个命名空间，并由值班记录提供。`account` 是统一账户名。`blind` 与 `obstruction` 是 JSON 布尔值。相同来件试重传只保留一份。`shadow-review` 保留选定线路、窗口内两版本的计数和收到的裁决条数，并返回同图逐帧核验：以 `line,window,camera,frame` 定位，两版评分齐备且 `digest`、`weather` 一致才配对；50 分起报障。每帧标记 `agreed`、`improved`、`regressed` 或 `pending`，并按天气汇总四类计数与理由。两版判定一致只是比较结果，不证明任何一版正确。翻转帧只有同地址同摘要的 `blind=true` 来件可作盲裁；合格面板至少含两个不同账号与两个不同审阅台；`desk` 等于评分 `producer` 的模型产出方来件无效，`blind=false` 不计，完全相同的重送只计一次，同地址不同摘要的来件视为另一张图。盲裁冲突、只有同台或同账号、缺版/摘要或天气不一致的帧保留待核。天气满足“有同图配对且无待核帧、无已证实退化”才进入试验公告 `scope`；`shadow-compare` 用同一评分文件对比两份裁决来件，输出相同计数下结论发生变化的帧。

`shadow-publish` 对同一 `line/window` 只派生一个 `trial-<sha256(line/window)[:24]>` 键，公告内容（含逐帧报告与 `issued_scope`）写入后不可变；同参数重放返回同一结果，不同内容用同键再签发会报 `notice key already has different contents`。工作台采用“先签已过核范围”的策略：首次材料中仍待核的雪天不进入 `issued_scope`（记录在 `insufficient_support`），雪岗继续原规程；同班晚到的完整复核快照整体替代初版输入做只读正式裁决，但不能扩大本班已签发的键。另一隔离档案可等完整材料后一次性签发全范围公告作对照。

领用 `claim` 时在领取事务前独立读取队伍当前在岗 `line/weather`，并与公告 `issued_scope` 核对：路段或天气不在范围时返回 `available:false` 与 `blocked`（`weather_out_of_scope`/`line_out_of_scope`），outbox 行不写 `delivered_at`，不得记为送达；队伍改派回许可天气后可领取同一原项，`delivered_at` 记为当前在岗修订，且 `UNIQUE(team,notice)` 与二次领取保证只送达一次。没有待领项时仍返回 `{'available': false}`；不带 `issued_scope` 的常规公告沿用按线路领取的旧行为。`scripts/shadow_handover.py` 用独立 CLI 进程演练上述调班、重启、拦截、回读与领取全过程并生成 `docs/shadow-handover-transcript.md`。

## 历史告警导出与正常派发

CSV 列为 `line,epoch,camera,frame,weather,detected,actual`。真假是 1 或 0，真实标签也可为空。空标签仍列入观察覆盖但不能当作负例。不同摄像机可重用帧编号。

`windows` 是已归档记录。一个已存线路时窗的汇总保持固定，完全相同的上传可重放。`score` 展示可比较样本的数量和警报质量。风险既可按全线路读取，也可查看每种天气和窗口。

发布时，同线路已在岗的队伍排入通知。`assign` 会在路线或天气变化时更新在岗修订。领用记录保留入队和当前在岗修订。
