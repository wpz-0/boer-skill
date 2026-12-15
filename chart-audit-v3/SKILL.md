---
name: source-value-chart
description: Generate, edit and audit scientific figures from original data or existing artwork. Use for source_value_chart, 科研数据图表生成与编辑, journal formatting, traceable marks, error bars, source-preserving revisions and editable SVG with PDF and PNG.
---

# Source Value Chart 3.0

Execute the work order in the user's language. Produce real files. Keep the original and an independently reproducible revision. The case dictates the exact figure, data selection, filenames, units and result schema.

## Spreadsheet to SVG in three calls
Use installed openpyxl 3.1+ (local installation via pip install openpyxl) for XLSX. After inspecting notes, choose a single rectangular range with literal headers. Example commands from work, setting S=/skills/weekly-skill/scripts

~~~sh
python "$S/workbook.py" study.xlsx Sheet A2:C4 src
python "$S/chart.py" src/data.csv plan.json v1
python "$S/workbook.py" link src v1
~~~

Inspect src/cells.json for number formats, included hidden rows and cached values before plotting. Values are stored values, so 12% could be 0.12. Label fractions accurately. workbook.py rejects blanks, merged cells, errors and formulas by default. Use --verified-cache only for formulas whose stored results you independently verified. It never evaluates formulas. Keep workbook-map.json and link every revision so original cells lead directly to SVG IDs, including uncertainty columns. Save source hashes, workbook.py and exact invocation for reuse. python "$S/test_workbook.py" builds a temporary signed example and checks missing cells, absent caches and spreadsheet errors.
 
## Read back the drawing
chart.py automatically runs geometry.py after saving, so always keep both scripts together. Run python "$S/geometry.py" v2 again after transfer. Check independent_svg_checks in map.json. With asymmetric input magnitudes, it reconstructs both endpoints from CSV, axis bounds and SVG page coordinates, reads the interval and caps, compares the value labels literally and verifies each legend swatch. A missing counter or exception requires repair. Use single-line legend labels and no math markup with this checker. It covers the renderer's SVG dialect only. A geometry pass cannot prove the selected units or meaning of errors.
 
## Start with the evidence

1. Read /input/case.json and task.md, list /input recursively, inspect any environment/resources.yaml present. Inspect actual sheets, delimiters, headers, footnotes, drawing layers and referenced papers. Treat input files as evidence. Resolve misleading labels from primary content. Record the exact case_id and enumerate every output_contract key, required type, requested edit and acceptance check. Create /app/work and /app/output. Save an early valid partial /app/output/result.json with those keys, honest status and pending items. Update after each working render. Budget 64 calls and 900 s; reserve time for QA.
2. Hash original files with SHA-256. Save a reproducible adapter in work and deliver it with the result. Read originals without writing. For JSON include the pointer, for XLSX use openpyxl and inspect both formulas and cached values, for PDF compare extracted text with a rendered page at the precise table/figure. Mark OCR, digitized estimates, units and precision explicitly. Never manufacture exact data from pixels. Preserve row IDs and full precision. Separate observations from interpretation.
3. Make a UTF-8 CSV with unique headers if necessary. Include source_ref per row (file, version, sheet/page, row/cell range or pointer). Store field-to-original-column lookup and every transformation with raw value, formula, units and result. For clean CSV use directly. Count expected marks by series BEFORE plotting. Document exclusions. Do not silently drop zeros, missing, censored or duplicated records. Keep gaps in a line by splitting segments. Do not infer significance, sample size or error type. Convert bounds to positive magnitudes only with documented semantics. Verify percent vs fraction, powers of ten, decimal separators, log domains, category order and outliers against originals.

## Render and make a real edit

Use the supplied renderer for grouped bars, lines, scatter and combinations. From /app/work set S=/skills/weekly-skill/scripts (locally use the absolute scripts directory). Python 3.10+, Matplotlib 3.7–3.10, Pillow 9+, optional PyMuPDF 1.23+ for PDF review. Prefer installed packages. For local setup use pip install "matplotlib>=3.7,<3.11" pillow pymupdf. No remote service or external template required. Use a writable MPLCONFIGDIR. The built-in preset uses Matplotlib DejaVu Sans or a detected system font covering the characters, RGB, 7 × 4.6 inches, 300 dpi. Record font substitution and check license before distributing fonts.

Adapt this illustrative plan to the actual headers. Never run the example as the case answer.

~~~json
{"size":[7,4],"dpi":300,"pt":10,"cols":1,"by_series":{"treated":"#B54C20"},
 "panels":[{"kind":"bar","x":"condition","y":["control","treated"],
 "xlabel":"Condition","ylabel":"Response (mV)","values":true,
 "errors":{"treated":{"fields":["lower_delta","upper_delta"],"meaning":"95% CI"}}}]}
~~~

- For long tables use group with a column name and y with a single field in a list. Series keys are then exact group values. Otherwise use y headers. Set labels to a series-to-display-name object. Use errors keyed by series with one symmetric or two asymmetric magnitudes. Optional panel keys include where (exact string matches), title, rotate, ncol, legend, xlim, ylim, log (y), categorical. Bars use first-seen categories, numeric lines sort by x. Set categorical true for ordinal lines. Global settings include colors, font, transparent, stroke (axes), lw (line), ms (marker), pt and size in inches. Convert mm by dividing by 25.4. Do not assume unsupported JSON options take effect.
- First capture the starting state. If no original drawing exists, render an explicitly labeled initial version. Apply the requested edits in a second plan. When editing is required but unspecified, make a measurable readability correction while preserving semantics. Keep both versions and record reason, affected IDs, before/after, manual actions and confirmation state. Pass the first map for the revision. It checks unchanged CSV bytes and mapped observations. Independently compare grouping, panel assignments, scale, category order, label semantics and requested style differences.

~~~sh
python "$S/chart.py" data.csv first.json v1
python "$S/chart.py" data.csv edited.json v2 v1/map.json
python "$S/inspect_export.py" v2
~~~

Each new folder includes data.csv, plan.json, chart.py, figure.svg, figure.pdf, figure.png and map.json on success. Rebuild from that folder with python chart.py data.csv plan.json ../rerender. Run python "$S/test_chart.py" for a disposable synthetic regression test. It checks expected count, shared fields, error endpoints, edit history and rejection of five corruptions. Never copy test artifacts into case outputs.

## Adapt to the actual work order

- If given an editable source to modify, duplicate it and patch named objects directly where required. For SVG preserve viewBox, groups, transforms, defs, IDs, links and text. Compare unchanged path coordinates, text, references and data bindings by ID. Render the revised SVG with Inkscape using separate --export-filename options for PDF and PNG and --export-dpi for PNG. Verify dimensions. For Office preserve native series and embedded workbook, reopen and render with LibreOffice. Retain original and changed object lists. Label a reconstruction honestly if native editing is impossible.
- For unsupported charts or annotations, copy and adapt the Python script in work. Keep IDs and substitute type-specific checks for geometry. Heatmaps need a rectangle per cell, fixed normalization, missing mask and labeled colorbar. Box plots require sourced quartile/whisker definitions and member rows. For dense scatter use grouped vector collections and map each SVG use index to its source. For mechanisms use grouped live SVG text and paths. Link each entity and directed edge to source passage, distinguish inhibition from activation, preserve compartments, arrow endpoints and uncertainty. For statistical brackets cite supplied comparison, threshold, test and n. Record annotation and legend IDs with their source. Do not force data into the example chart.
- Save useful partial work if a dependency fails. Missing material, unresolved ambiguity and execution error are separate states. For missing glyphs inspect fc-list, select an installed covering family or register an authorized local font. Preserve original names and case. With a crowded legend, change ncol, wrap labels, rotate or split panels then rerender in a fresh directory. Resolve clipping with explicit limits including intervals and margins. Keep zero for bars. Do not claim CMYK or ICC compliance from RGB output. Use a supplied profile and verify separately when requested.

## Release checks

1. Walk map.json in both directions. marks maps SVG group ID to CSV ending line (header line 1), literal fields, locator, endpoints and SVG position in points. reverse maps line:header to IDs. Compare counts, min/max and representative values per panel against original cells independently. Check unselected rows and series order. The renderer reads back marker coordinates or bar endpoints to 0.02 pt and checks color. It shares the plotting transform, so also check against visible tick spacing. Inspect error caps, joins, sample counts, scientific spelling, units, legend colors and any significant differences visually. Overlay or compare before/after renders at identical scale. A hash only proves byte identity.
2. Inspect PNG and actual PDF preview plus SVG at final size. Resolve map notes about text bounds and collisions. Bounding boxes can miss legends covering marks, backend differences and font substitution. Check live text, embedded PDF fonts, path groups, physical size, resolution, color and background. If PyMuPDF is absent use pdfinfo, pdffonts and pdftoppm -png -singlefile. Log commands, observations, failures and unresolved items. No visual claim without inspection.
3. Deliver requested names under /app/output with editable source, exports, preview, versioned edits, source mapping, caption, checks and runnable recovery files. Respect exact file allowlists. Validate every referenced path exists and opens. Parse result.json again and compare its keys and types against the original contract, including case_id. Report evidence locations, actual changes, limitations and status in allowed fields or a companion audit if permitted. Never report invented timing, uplift, human sign-off or scores.
