# 输出模板

所有文件 UTF-8。原 `output_contract` 指定了文件名或格式时以契约为准；要求 docx/其他格式时以这些 Markdown/TSV 为源再转换。

## 1. `bilingual.md`（脚本按此格式解析）

```markdown
# 双语对照 — <case_id>

源语言：en　目标语言：zh　范围：全文（P0001–P0042）

## P0001 | p.1 | heading

**原文**
Attention-free Transformers for Streaming Speech Recognition

**译文**
面向流式语音识别的无注意力 Transformer

**注** 标题：名词短语；"streaming" 按术语表译"流式"。

## P0002 | p.1 | paragraph

**原文**
We propose a fixed-window decoder. It reduces the word error rate by 2.1 points (p < 0.05) without increasing latency [3].

**译文**
我们提出一种固定窗口解码器。它在不增加延迟的前提下把词错误率降低了 2.1 个百分点（p < 0.05）[3]。

**注** "it" 指 fixed-window decoder；数字与引用原样保留；"without" 译为"在不……的前提下"。
```

- 标题行格式固定：`## P0001 | <定位> | <类型>`。
- 三个小节标题固定：`**原文**`、`**译文**`、`**注**`（注可空但标题保留）。
- 不要在 `**原文**` 下改动原文（包括明显错误，在注中指出）。

## 2. `translation.md`（仅译文，便于阅读）

```markdown
# <标题译文>

<段落译文，按原文顺序；标题层级与原文对应>

## 参考文献
<原文条目原样>
```

## 3. `glossary.tsv`

制表符分隔，首行表头固定：`term	译文	类型	依据	首见段	禁用变体`。类型取 `锁定 / 保留 / 待确认`。

## 4. `paragraphs.json`（由 `segment.py` 生成）

```json
{"page_markers": "form_feed", "paragraphs": [
  {"id": "P0001", "type": "heading", "page": "1", "section": "Title", "text": "..."},
  {"id": "P0002", "type": "paragraph", "page": "1", "section": "Abstract", "text": "..."}
], "removed": [{"page": "2", "text": "2", "reason": "page number line"}]}
```

## 5. `result.json`（契约未规定时）

```json
{
  "case_id": "<原样>",
  "status": "partial",
  "source_language": "en",
  "target_language": "zh",
  "range": "full",
  "bilingual": "bilingual.md",
  "translation": "translation.md",
  "glossary": "glossary.tsv",
  "paragraph_count": 42,
  "coverage": {"translated": 40, "total": 42, "missing": ["P0017", "P0018"]},
  "verification": "verification.json",
  "uncertainties": ["P0021 为 OCR 来源，数字 1.12 需核对原图"],
  "human_review_required": ["P0009 指代 it 可能指 model 或 dataset，译文中保留代词"],
  "terminology_changes": [],
  "notes": "脚本：0 错误 3 警告（已人工确认）"
}
```

## 6. `verification.json`（由 `verify.py` 生成）

含 `errors`、`warnings`、`stats`（段落数、数字/引用/公式不一致数、术语命中率、未译段）、`limits`（机械检查不证明语义正确）。
