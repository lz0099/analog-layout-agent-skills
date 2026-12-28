# 虚构案例 · 缓冲器的输出延迟

以下波形由手工构造，只用于核验脚本。设两份 CSV 的列为 `time,drive,sense`，时间单位秒、电压单位伏。把示例放在技能目录外的独立私有工作区。这里假定两个测试的激励和负载相同。

**前仿示例**　`before.csv`

```csv
time,drive,sense
0,0,0
1e-9,1,0
2e-9,1,1
3e-9,1,1
4e-9,1,1
```

**后仿示例**　`after.csv`

```csv
time,drive,sense
0,0,0
1e-9,1,0
2e-9,1,0
3e-9,1,1
4e-9,1,1
```

在 `fz/` 中调用，`WORK` 为两份文件所在的外部工作目录。

```bash
python scripts/compare.py --pre "${WORK:?}/before.csv" --post "${WORK:?}/after.csv" \
  --axis time --signal sense --reference drive --unit V --window 0 4e-9 \
  --level 0.5 --ref-level 0.5 --max-delay 3e-9 \
  --condition "人工构造的单次上升沿，同一负载假设" --report "${WORK:?}/comparison.md"
```

| 前仿条件 | 结果 | 规格判定 |
| --- | --- | --- |
| 0 至 4 ns，同向 0.5 V 交点 | 输入 0.5 ns，输出 1.5 ns，延时 1 ns | 未提供规格 |

| 后仿条件 | 结果 | 相对前仿 |
| --- | --- | --- |
| 同一窗口和交点 | 输入 0.5 ns，输出 2.5 ns，延时 2 ns | 增加 1 ns，变化 +100% |

**口径**　用两点线性插值确定上升沿，输出时刻减输入时刻。每份波形只有一对有效沿。

**总结**　构造的后仿延迟更长。实际工程需回查负载、上下游时序和可用余量，单次交点无法证明根因。
