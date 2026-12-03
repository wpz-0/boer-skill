# Evidence PDF Reader 2.0

Reusable local research-PDF extraction and actual-case delivery Skill for Bohrium 阅读01. It contains no official cases, answers, generated result files, model credentials or pretrained model weights.

## Run

Python 3.10+. Prefer the provided runtime; otherwise install requirements.txt (PyMuPDF, jsonschema). CPU only. Use SKILL.md for the Agent workflow.

```bash
python scripts/case_workflow.py prepare --case /input/case.json --work /app/work --out /app/output
# Agent reads briefs, retrieves evidence, inspects original crops and authors answers.json.
python scripts/case_workflow.py finalize --work /app/work --out /app/output --values /app/work/answers.json
```

Direct parse, targeted repair and source recheck are also available:

```bash
python scripts/parse_pdf.py actual.pdf --out output/document --ocr auto --preview-pages 1,3
python scripts/evidence.py output/document/parsed.json --query pressure --limit 8
python scripts/render_region.py actual.pdf --page 3 --bbox 40,80,550,390 --out output/region.png
python scripts/verify.py output/document/parsed.json --source actual.pdf
```

Use actual case paths, pages and contract. An intermediate parser export does not complete the task. Finalization checks the original JSON contract and supplied source references, but the Agent remains responsible for factual answers and visual verification.

## Changes from v1

- Normalize rotation before text/table/vector analysis; keep original preview orientation and recorded rotation matrix.
- Merged-table HTML retains actual inferred rowspan/colspan and emits covered anchors once; JSON keeps geometry and CSV keeps rectangular values.
- Compact brief, evidence.jsonl, facts.jsonl and targeted retrieval reduce context use. Section hierarchy, abstract, references, footnotes, equation markup and raster/vector figure associations remain explicit candidates.
- Preserve actual glyph origins when synthetic spaces obscure script baselines. Distinguish source text from tentative HTML markup; no fabricated LaTeX.
- Discover actual material paths, save partial output early, bound subprocess time and retain checkpoints.
- Validate source SHA256, re-extracted native text/geometry, original case ID/schema, exact supporting quotes and artifact files. Reject wrong types, missing fields and consistently forged copied text.
- Poppler text/word-box fallback when PyMuPDF is absent; explicitly reduced capabilities. Automated positive Poppler execution has not been validated on the development host.

## Reproducible verification

```bash
python examples/demo.py --out local-validation/base
python examples/regression_v2.py --out local-validation/extended
```

Measured on Python 3.14.4 / PyMuPDF 1.28.0: **18/18 base controls and 24/24 extended controls passed**. Base controls include multicolumn/spanning order, tables, repeated headers, scans, OCR recovery and encryption. OCR-positive testing used upstream English tessdata_fast language data. Extended controls cover rotated/cropped geometry, blank pages, hierarchy, abstract, references, vector regions, real raised/lowered spans, Greek glyphs, merged HTML, source tampering and actual JSON-contract delivery/rejection.

A direct v1 comparison on the generated 90-degree fixture found three raw lines outside its recorded rotated page rectangle; v2 records the correct unrotated rectangle. V1 merged-table HTML emitted no colspan attributes; v2 emitted the eight physical anchor cells with their spans.

A separate public-paper smoke check used [Attention Is All You Need](https://arxiv.org/abs/1706.03762), downloaded from the public arXiv PDF endpoint on 2026-12-03, SHA256 bdfaa68d8984f0dc02beaca527b76f207d99b666d31d1da728ee0728182df697. It parsed 15 physical pages and 1,048 native lines; source hash and native text/geometry rechecks passed on all 15 pages. This is provenance validation, **not** extraction recall or scientific-answer accuracy. Some attention-visualization grids were table candidates and some borderless tables were missed by ruled mode; SKILL.md requires caption-by-caption crop review and targeted text-mode repair. No source PDF is bundled.

These development controls do not predict an official score. Semantic correctness, OCR recall, arbitrary reading order and faithful formula transcription remain unmeasured. Official harness evaluation is separate.

## Exports and limits

parsed.json retains raw source lines/spans, source block identity, physical page and page_label, bboxes, normalized rect, display_rect/original_rotation/rotation_matrix, methods, reading-order permutation, marginalia, paragraphs, cells/spans, previews and issues. Structure JSONs, evidence/facts JSONL and brief.md are retrieval aids. Every structural label is a candidate. HTML/JSON preserve merged spans; CSV alone cannot. Original and overlay PNGs are actual source renderings.

verify.py checks partition/coverage invariants, IDs, geometry bounds, artifacts and source bytes/native text when --source is provided. It cannot establish that all visible content was extracted or that an answer follows scientifically. case_workflow.py uses preinstalled jsonschema when available, otherwise a visible restricted validator; unsupported constraints fail explicitly. It never substitutes a guessed answer. Prose contracts require explicit Agent interpretation. Encrypted inputs require the direct parse/verify route with an authorized password.

OCR requires language data (not bundled). Prefer resource-manifest paths; pass --tessdata or TESSDATA_PREFIX. MuPDF can run integrated OCR without a separate Tesseract executable. Unicode absolute Windows paths may require a relative data path. Non-Latin OCR was not validated locally. Native OCR does not reconstruct scanned table cells.

Poppler fallback requires pdftotext and emits partial word-box content without fonts, native table structure or OCR. Missing backends fail with explicit diagnostics. No paid service is required. Dense math, broken font mappings, marginalia, borderless/continued tables, captions spanning columns and diagram boundaries need source-image review.

## Provenance, licensing and contribution

Original code is MIT-licensed; see LICENSE. PyMuPDF/MuPDF has upstream AGPL/commercial licensing, not relicensed by this project. Tessdata language files follow their upstream license and are not bundled. Public workflow references and primary documentation are listed in references/design-provenance.md; no third-party implementation was copied.

Version 2.0, 2026-12-03. Defect reports should include a redistributable minimal generator, engine version, expected result, observed result and actual crop. Preserve raw evidence and add a behavioral regression for geometry changes. Never commit private input papers or credentials.
