# 监控数据和用户操作

影子分数 CSV 列为 `line,window,camera,frame,digest,weather,version,producer,score`。`digest` 是小写 SHA-256 图像摘要。`score` 是 0 到 100 的整数，50 分起报障。`producer` 是负责该模型输出的台。

每行裁决 JSON 是 `line,window,camera,frame,digest,account,desk,blind,obstruction`。`desk` 与来源台使用同一个命名空间，并由值班记录提供。`account` 是统一账户名。`blind` 与 `obstruction` 是 JSON 布尔值。相同来件试重传只保留一份。`shadow-review` 当前列出选定线路、窗口内两版本的计数和收到的裁决条数。

## 历史告警导出与正常派发

CSV 列为 `line,epoch,camera,frame,weather,detected,actual`。真假是 1 或 0，真实标签也可为空。空标签仍列入观察覆盖但不能当作负例。不同摄像机可重用帧编号。

`windows` 是已归档记录。一个已存线路时窗的汇总保持固定，完全相同的上传可重放。`score` 展示可比较样本的数量和警报质量。风险既可按全线路读取，也可查看每种天气和窗口。

发布时，同线路已在岗的队伍排入通知。`assign` 会在路线或天气变化时更新在岗修订。领用记录保留入队和当前在岗修订。
