# result.json 与交付约定

平台要求：`/app/output/result.json` 必须包含 `case_id` 和 `case.json` 中 `output_contract` 的**全部字段**，并诚实给出状态、来源、不确定性和修改记录。

## `lt.py result` 自动提供
| 键 | 内容 |
|---|---|
| `case_id` | 取自 `case.json`（`case_id`/`id`/`caseId`） |
| `status` | 仅为草稿状态。`success`：全部译完且无 error/review；`partial`：有 pending、未译、缺失文字页或 review；`partial_unresolved_errors`：译完但仍有 error；`unable`：抽不出文本。最终成功还需人工/模型语义复核、原文覆盖核对及全部必需文件完成。 |
| `sources` | 输入文件、抽取后端、是否有完整文字层、无文字页、OCR 页、`evidence_index`（每段 id/页码/类型/原文前 80 字） |
| `uncertainty` | pending ids、未译 ids、未解决 error 数、全部 review/error 条目、你的 `--note` |
| `change_records` | 每段译文的修订历史（前后版本） |
| `artifacts` | 已生成的文件名 |
| `translation_stats` | 段数、已译数、检查摘要 |

## 契约字段 → 自动映射（按字段名关键词）
`bilingual/parallel/align/segment/paragraph` → 逐段对照列表（id、页码、source、translation、state、basis）；`glossary/term` → 术语表及使用统计；`evidence/source/citation/locator` → 证据索引；`uncertain/limit/caveat/review` → uncertainty；`change/revision/edit` → 修订记录；`check/verif/qa/quality` → 检查摘要+条目；`translation/translated/target/text/result/answer` → 译文全文；`artifact/file/output` → 文件列表；`stat/summary/metric` → 统计。

**不能映射的字段**（脚本会打印 `MISSING` 并置 null）：由你读 `output_contract` 的说明后写真实内容，放进 JSON 文件，再 `result --extra`：
```bash
cat > /app/work/extra.json << 'J'
{"reading_notes": "……基于实际译文与检查结果的说明……"}
J
$LT result --case /input/case.json --extra /app/work/extra.json --note "范围：全文；仍有 2 处数值待人工确认"
```
若契约要求的字段**类型/结构**与自动值不同（例如要对象数组而脚本给了字符串），以契约为准，在 `extra.json` 里覆盖。

## 诚实性
- 不虚构基准分数、不虚构软件状态或科学数据；平台自己记录模型、预算与 trace。
- 未解决的 error、未译段、OCR 存疑、图表内文字未覆盖，都必须出现在 `uncertainty` 里。
- 结果必须由实际运行得到，不提交预先写好的答案。

