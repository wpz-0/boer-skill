---
name: weekly-skill
description: 科研文献翻译工作流（英→中为主，可反向）。把真实论文 PDF/文本翻成"可核验的双语对照"：术语表锁定并由脚本强制校验、长文按语义分段续译不漏段、数字/单位/公式/文献编号/图表号由脚本回查、否定与限定条件做逐句自检，每段可回指原文页码。只要任务涉及"翻译论文/文献/摘要/章节、双语对照、术语统一、译文核验、PDF 论文翻译"就使用本 Skill，即使题目没有明说"术语表"或"双语对照"。
---

# 文献翻译 Skill（术语稳 · 段落全 · 关系准 · 可核验）

目标：把一篇（或明确段落区间的）真实文献翻成**可用的双语对照结果**，而不是只给大意。
核心思路：**让模型负责翻译，让脚本负责"不漏、不错位、不改数字、不换术语"的强制检查。** 所有关键结论必须能回到原文页码/段号。

```bash
LT="python3 /skills/weekly-skill/scripts/lt.py"   # 找不到就: find / -name lt.py -path '*weekly-skill*' 2>/dev/null
```
默认工作目录 `/app/work`，输出目录 `/app/output`（可用环境变量 `LT_WORK` / `LT_OUT` 覆盖）。依赖：Python3 标准库；PDF 用 `pdftotext`（poppler），有 pdfplumber/pypdf/tesseract 时自动作回退/OCR。

## 预算意识（平台限制：64 次模型请求 / 900 秒 / 每次响应 ≤16384 token）
- 能合并成一条 bash 的就合并（`ingest` + 下一个 `batch` 写在同一条命令里）。
- 每批译文**不要超过约 9000 个源字符**（`batch` 默认值），单次响应写不下就会被截断，**被截断的批次必须重做**。
- **尽早落盘**：第一批翻完就跑一次 `render` + `result`，之后每轮都覆盖更新。临近 600 秒或 50 次请求时停止新翻译，直接收尾，未译部分如实标注。
- 修正轮最多 2 轮，只重译被标记的段落（`batch --flagged`），不要重写全文。

## 流程

### 0. 读任务（1–2 次请求）
读 `/input/case.json` 和 `task.md`，确认并记下：①翻译范围（全文 / 页码区间 / 段落区间）②语言方向（默认英→中；`--tgt`、`--src` 可改）③是否给了术语表或指定译名 ④`output_contract` 里要求的**全部字段名**和 `case_id` ⑤输入文件路径。不要凭文件名或领域标签猜内容，以实际文件为准。

### 1. 抽取与分段
```bash
$LT extract /input/<paper>.pdf [--pages 1-6] [--tgt zh] [--src en]
```
输出 `segments.json`：每段有 `id`(S0001…)、`page(s)`、`kind`(title/heading/para/caption/equation/table/reference/front)、`action`(translate/keep)。脚本已自动：去页眉页脚、断字重连、跨页/跨栏断段合并、识别公式/表格数据/参考文献/作者行为 `keep`。
- 看终端摘要：`pages_without_text` 非空 → 该页无文字层且 OCR 失败，**不要编造**，最终 status 写 partial 并说明页码；`ocr_pages` 非空 → OCR 文本，数字单位需人工复核。
- 范围只是部分页/段时：用 `--pages`，或 `$LT mark --ids S0100-S0180 --as keep` 排除范围外的段。
- 抽取误判（例如把正文当成 heading）可用 `mark --kind para --as translate` 改。公式图片、表格图片抽不出时，不要硬译，写 `[未译: 公式为图片]`。
- 版式细节与异常处置见 `references/pitfalls.md`。

### 2. 术语表（先于翻译，全篇锁定）
1. 若任务/case 给了术语表：整理成 TSV 先导入（状态 `locked`），**以给定为准，不得自行改译名**。
2. 否则：`$LT glossary init`（自动抽取 "全称 (ABBR)"、高频术语、标题词）→ `$LT glossary show` → 你挑出真正的领域术语（约 25–60 个，丢弃噪音），一次性写出 TSV 并导入：
```bash
cat > /app/work/my_terms.tsv << 'T'
photocatalytic hydrogen evolution	光催化析氢	locked	光催化产氢|光催化制氢	
AQY	AQY	locked		缩写保留
T
$LT glossary import /app/work/my_terms.tsv && $LT glossary prune
```
列：`src<TAB>tgt<TAB>status<TAB>avoid(用|分隔的禁用译法)<TAB>note`。译名优先采用学科通行译法（全国科学技术名词审定委员会规范名、教材通用名）；拿不准的写 `note`，并在译文中用 `%% note:` 说明。

### 3. 分批翻译（循环）
```bash
$LT batch                      # 打印下一批：锁定术语命中 + 上一段译文尾部(接续上下文) + 带段号的原文
# 你把译文写成文件（格式见下），然后：
$LT ingest /app/work/batches/batch_001.tgt.txt && $LT batch
```
**译文文件格式**（纯文本，不是 JSON，避免转义问题）：
```
@@S0004
石墨相氮化碳（g-C3N4）是一种无金属光催化剂。……
%% note: "only 15% lower" 译为"仅……低 15%"，保留限定词
@@S0005
1. 引言
```
硬性规则：
1. **每个 `@@ID` 都要输出，顺序不变，一段一块**；不合并、不跳过、不重复、不新增段号。
2. 译整段，不是摘要或改写；每个源句至少对应一个译句，可拆长句但不得丢信息、不加原文没有的内容。
3. **锁定术语逐字使用**；同一术语在标题、摘要、正文、图注、结论中同一译名。首次出现可写"中文名（English, ABBR）"，之后不再换说法。
4. **原样保留**：数字、小数、科学计数、单位（含前缀与指数）、公式/LaTeX/变量符号、化学式、基因/物种名、文献编号 `[12]` 与 `(Smith et al., 2020)`、作者姓名、图表/公式/章节编号（`Fig. 3`→`图 3`，数字不变）。
5. **关系准确**（脚本只能粗查，主要靠你）：指代对象（which/this/the former/其/该）、否定范围（not only…but also、no longer、neither…nor）、限定条件（only、at least、up to、approximately、except）、因果与让步（because/thus、although/however）、比较与程度（more than、significantly 与"显著"仅用于统计显著时的区分）、语气强度（may/suggest ≠ show/demonstrate，不得升级或降级）、respectively 的一一对应。
6. 标题/章节名/图注/表头要译；`keep` 段（公式、表格数值、参考文献条目、作者单位）不译，不要写进译文文件（除非你要覆盖）。
7. 需要说明时加 `%% note:`（每条一行）：术语选择依据、歧义指代的判断、数值/文字前后矛盾、OCR 存疑、你不确定的地方。**拿不准就标注，不要含糊处理。**
8. 译不了的：整块写 `[未译: 具体原因]`（如公式为图片、文字层乱码），不要编造。想原文保留：写 `[KEEP]`。
9. 中文排版：中文语境用全角标点；数字与单位保持原写法；术语首现括注英文。

### 4. 核验与修正
```bash
$LT check              # 生成 check_report.json + /app/output/human_review.md，终端打印 error
$LT batch --flagged    # 只取被判 error 的段（含你上一版译文）重译 → ingest → 再 check
```
`check` 检查：未译/多余段号、重复译文、与原文相同；数字与数量（含出现次数）、数值+单位组合、图表公式章节编号、文献编号与作者-年份、`$…$` 公式原样、含数字字母的符号（H2O、IL-6）、缩写丢失；中文译文长度比（漏译/注水）、未译英文长段；**逐句**的否定/限定/因果/让步/语气词对应；术语表强制（锁定译名缺失、禁用译法出现）。
- `error` 必须修；`review` 逐条看一眼：是真问题就修，是误报（如数量词换了表达）就保留，并在 `$LT result --note` 里写明。
- 最多修 2 轮。仍存在的 error 必须写进最终说明，**不得宣称"已全部核验通过"**。

### 5. 输出
```bash
$LT render                     # translation.md / bilingual.md / bilingual.html / bilingual.json / glossary_final.tsv
$LT result --case /input/case.json --note "<一句话说明范围与局限>" [--extra /app/work/extra.json]
```
- `render` 产出双语对照（段号·页码·类型，原文引用块 + 译文 + 译法依据 + 未解决告警）。需要 PDF 预览时 `render --pdf`（有 chromium 才行，没有就如实说无预览）。
- `result` 读取 `case.json` 的 `output_contract`，按字段名自动填充 `result.json`，并**始终包含** `case_id`、`status`、`sources`（页码/段落证据索引）、`uncertainty`、`change_records`、`artifacts`。**无法自动映射的字段会列为 MISSING 并置 null：必须由你写真实内容放进 `extra.json` 再重跑 `result`**，不得留 null、不得编造。字段对应与 status 取值见 `references/output_contract.md`。
- 收尾前自检：`result.json` 含契约里全部字段与 `case_id`；status 与事实一致（`success` / `partial` / `partial_unresolved_errors` / `unable`）；人工需确认的清单在 `human_review.md`。

## 不要做的事
- 不要跳过脚本检查直接宣称完成；不要把"大意""摘要"当译文；不要为凑完整而编造缺失页的内容、数据或参考文献。
- 不要在译文里改写数字（如把 4.2 写成 4.5）、换算单位、"纠正"原文错误——原文疑似有误时照译并写 `%% note:`。
- 不要翻译参考文献条目、代码和公式；不要自行新增术语译名而不入表。
- 材料缺失 / 无法判断 / 运行失败要分别说明，别混在一起。

## 文件说明
- `scripts/lt.py`：全部子命令（extract / mark / glossary / batch / ingest / status / check / render / result）。
- `references/pitfalls.md`：译法细则、版式与异常处置（无文字层、公式图片、双栏、乱码、混合语言）。
- `references/output_contract.md`：`result.json` 字段映射、status 取值、诚实性要求。
- `references/example.md`：**示例**输入/调用/输出（仅作格式演示，不是正式案例结果）。

局限：句子对齐的逐句检查在中英句数相同时生效，否则退化为整段检查；否定/限定检查是启发式，只负责提示人工复核；扫描件质量差时数字与符号需对照页面图像确认。
