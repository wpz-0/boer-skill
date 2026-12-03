# Evidence PDF Reader 1.0

A local, auditable PDF parser and Agent workflow for Bohrium 阅读01. Its primary capability is geometry-aware reading order with source-preserving extraction and targeted visual repair. Official cases and outputs are not included.

## Install and invoke

Python 3.10+; tested locally with Python 3.14, PyMuPDF 1.28.0. Use the supplied runtime when present. Otherwise `python -m pip install -r requirements.txt`. CPU only. OCR requires Tesseract-compatible language data; PyMuPDF's integrated OCR can work without a separate Tesseract CLI. Set `TESSDATA_PREFIX` or pass `--tessdata DIRECTORY` containing `eng.traineddata` (and any additional requested languages). Tested with upstream `tesseract-ocr/tessdata_fast` English data; language packs are Apache-2.0 upstream resources and are not bundled in the Skill. Use runtime-provided packs first. On Windows a relative path can avoid Unicode absolute-path handling failures. No cloud credentials. PyMuPDF's MuPDF engine is AGPL/commercial dual-licensed; follow its upstream license when redistributing or embedding. This repository's original scripts and instructions are MIT-licensed; this does not relicense dependencies.

```bash
python scripts/parse_pdf.py input.pdf --out output/document --ocr auto
python scripts/verify.py output/document/parsed.json
python scripts/render_region.py input.pdf --page 1 --out output/page1.png
```

The Agent reads SKILL.md, runs the extractor, inspects the images, repairs only ambiguous regions, and writes the requested case result with sources. Parser exports alone are not final case completion. At evaluation time use `/input`, `/app/work`, `/app/output`, and `/skills/weekly-skill` as specified by the organizer.

## Output schema

`parsed.json` contains input SHA256, engine/version, status, page_count, physical pages, page_label, page rectangle/rotation, raw lines/spans with bbox/font/origin, heuristic types, reading_order, excluded_marginalia, paragraphs, table cells/spans, image rectangles, issues and preview paths. `document.md` provides readable text with evidence IDs. Each table also has JSON and a rectangular HTML review view; the JSON retains inferred merged spans. Original and overlay PNGs are real renderings of the input. Text remains unchanged in raw fields. Repaired output belongs in separate change records.

The raw line list retains every extracted native line. The reading-order permutation plus excluded marginalia partitions that list; verify.py checks this invariant and artifact existence. These are internal consistency checks, not a measure of extraction recall against all visible PDF content.

Illustrative input: a PDF containing the sentence `Temperature was 300 K.` on physical page 1. Illustrative output fields, **not an official answer**:

```json
{"case_id":"example-only","status":"partial","parameters":[{"name":"Temperature","raw_value":"300","raw_unit":"K","evidence":{"page":1,"element_id":"p0001-l00001"}}],"uncertainty":["Example: actual bbox and element ID must come from the real extraction."]}
```

Generate and run a synthetic minimum example with `python examples/demo.py --out demo-output`. It creates actual PDFs at runtime and tests multicolumn order, a spanning heading, table cells, repeated headers, scans and encryption. It is a development fixture, not a formal test case. Do not submit generated answers as official results. Compare original/overlay images in the demo output visually.

## Design and limits

Recursive XY-cut prefers real vertical whitespace (columns); horizontal cuts release spanning elements. It avoids the common y-first interleaving baseline. Large span gaps are split without changing span text. Repeated margin candidates are separated without deleting source evidence. Ruled tables retain geometry and candidate merged spans. OCR is applied locally and failure remains explicit. Source-indexed repair allows individual uncertain regions to be improved without repeating whole-document extraction.

No rule-based parser guarantees all layouts. Rotated text, marginal notes, dense math, borderless/continued tables, vector figures, broken font maps and non-Latin scans need image review. The parser classifies candidates; the Agent verifies requested structure and transcribes locally where necessary. Raster figure inventory does not cover vector graphics. Native OCR preserves words but does not solve scanned table structure. The script does not automatically join continued tables or invent LaTeX. Blank, missing, encrypted and unreadable inputs have distinct diagnostics. Network access is unnecessary after dependencies are installed.

For unknown language packs or unavailable OCR, inspect the rendered page and use available tools; report remaining uncertainty with physical page and region. For missing files, malformed PDFs or wrong passwords, error.json/parsed.json preserves the reason and exits nonzero when no pages can be parsed. Run `--help` for CLI options. Use `--pages` for targeted re-extraction; omitted pages are not implied to be covered.

## Maintenance and contribution

Version 1.0, 2026-12-03. Reproducible defects should include a redistributable minimal PDF generator, engine version, expected reading order or cell value, observed result and page crop. Add meaningful fixtures before changing geometry thresholds. Do not redistribute private input papers or credentials. Improvements are welcome through GitHub issues/pull requests in the linked public repository.

Upstream APIs: https://pymupdf.readthedocs.io/en/latest/page.html and https://pymupdf.readthedocs.io/en/latest/textpage.html .
