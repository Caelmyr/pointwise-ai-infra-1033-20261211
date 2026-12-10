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
```

影子比较目前读取模型分数和裁决来件，返回各版本、天气的告警计数和来件总数。`shadow-publish` 消费同一组参数，按线路和窗口分配固定试验公告键，再写入在岗队列。每个已签发公告键的内容保持固定。`--workdir` 为公告和巡检队列指定档案位置。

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

`--workdir` 可为两个调度站隔离磁盘状态。`GET /routes` 提供调阅路径。`windows` 列出档案，`describe` 检查单窗口，`sweep` 查看不同门槛的天气覆盖。

## 可选容器部署

```sh
docker compose up --build
```
