# 示例（仅演示格式，非正式案例结果）

输入（示例）：一页英文论文 PDF；任务：翻译全文为中文双语对照。

```bash
LT="python3 /skills/weekly-skill/scripts/lt.py"
$LT extract /input/paper.pdf --tgt zh
# segments=15 translate=11 keep=4 ...
$LT glossary init --min-freq 2 && $LT glossary import /app/work/my_terms.tsv && $LT glossary prune
$LT batch
# ...写 /app/work/batches/batch_001.tgt.txt...
$LT ingest /app/work/batches/batch_001.tgt.txt
$LT check
# [error] S0004 number_missing: ... 4.2 (source x1, translation x0)
# [error] S0004 citation_missing: [1,2]
# [review] S0004 negation_dropped: source negation cue 'not' ... [sentence 3/3]
$LT batch --flagged     # 取回 S0004 连同旧译文，修正后 ingest
$LT check && $LT render && $LT result --case /input/case.json --note "示例"
```

示例译文块：
```
@@S0004
石墨相氮化碳（g-C3N4）是一种无金属光催化剂。我们表明，在可见光（λ > 420 nm）下析氢速率可达 4.2 mmol g-1 h-1，仅比负载 Pt 的样品低 15% [1,2]。然而，该活性在运行 50 h 后并未下降。
%% note: "only 15% lower" → "仅……低 15%"；"does not decrease" → "并未下降"
```

示例 bilingual.md 片段（示意）：
```
### S0004 · p.1 · para · translated
> Graphitic carbon nitride (g-C3N4) is a metal-free photocatalyst. ...

石墨相氮化碳（g-C3N4）是一种无金属光催化剂。……

*译法依据/说明: "only 15% lower" → "仅……低 15%"*
```

