# 最小调用示例（虚构演示，非正式案例）

输入是 `assets/fixture/source.txt`：一篇**虚构**的两栏风格英文短文（3 页，含页眉、页码、跨页断词、公式 (1)、Table 1、Figure 1、3 条参考文献）。下面的输出全部由本 Skill 的脚本与流程在该输入上实际运行得到，仅用于说明接口与格式，不代表任何正式案例的结果。

## 1. 调用

```bash
# ① 分段编号（全文编号；范围翻译时加 --range P0005-P0007）
python scripts/segment.py assets/fixture/source.txt --out work/paragraphs.json --src-md work/source.md

# ② Agent 阅读 source.md，建立 glossary.tsv，然后逐段翻译写入 bilingual.md（格式见 output-templates.md）

# ③ 机械核验
python scripts/verify.py --paragraphs work/paragraphs.json --bilingual bilingual.md \
    --glossary glossary.tsv --report verification.json
```

## 2. 分段输出节选（`source.md`）

```markdown
## P0007 | p.1-2 | paragraph

Streaming recognizers must emit stable word boundaries ... when the window is shortened to five frames [1]. ...

## P0010 | p.2 | equation

L = w + p_r * c,   (1)

## P0013 | p.2 | caption

Table 1: Word error rate (%) by condition.
```

24 段：heading 8 / paragraph 7 / equation 1 / caption 2 / table_row 3 / reference 3；页眉与页码共 4 行被移除并记录在 `removed`。

## 3. 术语表节选（`glossary.tsv`）

```
term	译文	类型	依据	首见段	禁用变体
fixed-window decoder	固定窗解码器	锁定	题名核心概念；与 adaptive approach 对举	P0001	固定窗口解码器;固定窗解码方法
word error rate	词错误率	锁定	ASR 领域标准译法；表 1 的指标名	P0005	误码率;词差错率
GNN（示例）	GNN	保留	缩写首次出现处给出全称	P0003	
```

## 4. 双语对照节选（`bilingual.md`）

```markdown
## P0018 | p.3 | paragraph

**原文**
The noisy-speech gain is 2.4 points and is significant (p = 0.02), whereas the read-speech difference is not significant. Although the rescoring adds about 1.9% compute on average, latency stays within 10 ms.

**译文**
噪声语音上的收益为 2.4 个百分点，且具有统计显著性（p = 0.02）；而朗读语音上的差异并不显著。尽管重打分平均增加约 1.9% 的计算量，延迟仍保持在 10 ms 以内。

**注**
"points"指百分点的差值，译为"个百分点"；原文 "differ-ence" 为提取时残留的断词，已按 difference 理解。
```

## 5. 核验报告节选（`verification.json`）

```json
{"errors": [], "warnings": [],
 "stats": {"paragraphs_total": 24, "translated": 24, "number_mismatch": 0, "citation_mismatch": 0,
           "math_mismatch": 0, "float_mismatch": 0, "term_miss": 0, "forbidden_variant": 0, "untranslated": 0}}
```

注入错误时的报告示例（来自 `scripts/selftest.py`）：删掉 P0011 → `paragraph not translated: P0011`；把表中的 9.5 改成 9.6 → `P0016 number missing in translation: 9.5%`；把"固定窗解码器"写成禁用变体 → `P0005 forbidden variant '固定窗口解码器'`。

## 6. 结构化结果（`result.json`，契约未规定字段时）

```json
{"case_id": "fixture-demo-001", "status": "complete", "source_language": "en", "target_language": "zh",
 "range": "full", "bilingual": "bilingual.md", "glossary": "glossary.tsv", "paragraph_count": 24,
 "coverage": {"translated": 24, "total": 24, "missing": []}, "verification": "verification.json",
 "uncertainties": [], "human_review_required": [], "terminology_changes": [], "notes": "..."}
```

完整示例文件见 `assets/fixture/`（source.txt、paragraphs.json、source.md、glossary.txt（制表符分隔，同 glossary.tsv 格式；作为 Skill 资源打包时用 .txt 扩展名）、bilingual.md、verification.json、result.json）。
