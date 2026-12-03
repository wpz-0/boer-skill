---
name: latex-evidence-build
description: Write, repair and migrate research LaTeX projects using the supplied scientific material and required template. Build the real editable project, diagnose file/line root causes, verify formulas, tables, citations and source provenance, and deliver the actual output contract with reproducible build evidence.
---

# LaTeX Evidence Build 3.0

Deliver the requested manuscript and an independently rebuildable project. A PDF alone, a suggested patch, or a list of errors does not finish a writing/repair task. Read actual materials; neither filenames nor example content establish scientific facts.

## Start from the real case

Read `/input/case.json`, `task.md` (or `/input/task.md`) and supplied `environment/resources.yaml`. Identify exact case_id, requested writing/editing scope, audience/language, template and version, engine, bibliography backend, required files and **all fields and types in the original output_contract**. Inspect actual files and any local template instructions. Work under `/app/work`, deliver under `/app/output`. Use the actual resource paths, not guessed tools. Normally this Skill is installed at `/skills/weekly-skill`; resolve its real directory if different.

Inventory and save an honest partial result immediately:

```bash
python /skills/weekly-skill/scripts/delivery.py prepare --case /input/case.json --input /input --out /app/output
python /skills/weekly-skill/scripts/texcheck.py scan /input/ACTUAL_PROJECT --out /app/work/input-scan.json
```

The scripts expose real files, roots, include dependencies, packages, label/citation problems and contract schema. They do not write scientific prose or infer answers. If the manuscript is supplied as ZIP, extract into a dedicated working directory with path traversal checks; inspect all included files. Copy the complete required project to `/app/output/project/` and edit that copy. Keep originals intact. If no project exists, create one from the actual requested template. Scan the final project, too. Replace all illustrative paths in commands with real paths.

## Write and repair with source invariants

Before editing, record a compact checklist of requested changes, required template items, and protected scientific facts. Read supplied PDF pages with installed `pdftotext -layout` or PyMuPDF; inspect equation/table images when text extraction is ambiguous. Read supplied .tex/.bib/data rather than reconstructing from task labels.

Keep **fact → source file + exact location + supporting quote → destination file/line** mappings for numbers, units, symbols, conditions, citations, captions and scientific conclusions. For text sources, evidence objects can use `{file, line_start, line_end, quote}`. For PDFs use `{file, page, quote}` (physical page, one-based); visually transcribed evidence additionally needs a page/crop reference and an explicit transcription note. Do not invent absent authors, identifiers, DOIs, measurements, ethics declarations or conclusions. Distinguish formatting changes from scientific corrections. Conflicting originals remain unresolved with both locations until justified by supplied evidence.

Write or edit real `.tex`, `.bib`, figures and local class/style files. Preserve the required document class, its options, dimensions and bibliography conventions. Do not replace a missing required template with `article` and claim compliance. If a diagnostic fallback is useful, label it separately and keep final status partial until the requested template is built.

Before finalizing revisions, run `python /skills/weekly-skill/scripts/texcheck.py compare ORIGINAL_PROJECT /app/output/project --out /app/output/scientific-delta.json`. Review numerical additions/removals, literal formula/table changes and class differences against authorized edits and source evidence. This is a lexical warning, not proof of semantic preservation.

For edits, capture actual before/after changes with `python /skills/weekly-skill/scripts/delivery.py diff ORIGINAL_PROJECT /app/output/project --out /app/output/change-records.json`; annotate the actual reason and source for each change.

Read **references/repair.md** for the relevant formula, table, bibliography, template or root-cause problem. In particular: escape text-special characters without escaping math/commands; align multiline equations without changing operators/subscripts; preserve table headers/units/precision/notes; resolve citation keys from actual bibliography records; repair labels at their true semantic target. Do not silence warnings by deleting equations/citations, adding dummy bibliography entries, clipping tables, suppressing diagnostics, or scaling an unreadable wide table.

Create `/app/work/answers.json` early using the **exact original contract**, with honest partial values where permitted, and revise incrementally. Store audit details separately when additionalProperties is false. Do not guess the meaning/type of a field from its name.

## Compile, diagnose, repair, verify

Select the task's engine first. If unspecified, inspect `% !TeX program`, template instructions and the reachable preamble: fontspec/unicode-math/xeCJK require a Unicode engine; ctex and system CJK fonts usually call for XeLaTeX; conventional English projects usually use pdfLaTeX. Never silently substitute an engine required by the task.

```bash
python /skills/weekly-skill/scripts/texcheck.py build /app/output/project --main main.tex --engine pdflatex --out /app/output/build --timeout 180
```

Engine choices: auto, pdflatex, xelatex, lualatex, tectonic. Prefer explicitly requested engine. The build uses a **fresh isolated copy**, disables shell escape, records actual argv/cwd/exit codes/timing, runs bibliography only when indicated by generated aux/bcf, and repeats TeX until auxiliary state stabilizes within the pass budget. Optional `--bib auto|bibtex|biber|none`, `--passes 5`, `--bundle PATH` and `--offline` (Tectonic) allow actual environment choices. Build directories must be outside the source project. Missing compiler/package/font/class/backend is reported, not fabricated. No blind package installation: use manifest-provided packages and install only a diagnosed, permitted dependency with a bounded attempt. Tectonic is a Unicode fallback only when the template/task permits it; its automatic resource access can fail offline.

Read `build-report.json`, including all diagnostics, unresolved refs/cites, missing characters and layout warnings. Parse an existing log with:

```bash
python /skills/weekly-skill/scripts/texcheck.py log ACTUAL.log --out /app/work/diagnostics.json
```

Fix the earliest independent root causes, not every cascade. Preserve exact file/line/message and the responsible source change. Rebuild after repairs; exit code zero with an old PDF is not success. At most 2–3 focused repair cycles; avoid repeating an unchanged failing command. A genuine dependency failure should retain editable sources and truthful partial output.

Separate **compile success**, **reference convergence**, **template compliance**, **scientific fidelity**, and **visual review**. The script verifies only mechanical conditions. A clean build is not proof of the science or layout. Render the actual new PDF with installed pdftoppm or PyMuPDF and inspect pages, especially the first page, equations, tables, bibliography and changed regions. Confirm no `??`, missing glyphs, overflow/cropping, overlaps, broken math or illegible table text. Do not say images were inspected merely because they were generated. For an existing reference PDF compare changed pages and unchanged required layout; only reproduce figures if the actual task asks for it, using real provided data/parameters and explicit units.

With PyMuPDF available: `python /skills/weekly-skill/scripts/pdfcheck.py ACTUAL_BUILT.pdf --out /app/output/previews [--reference ACTUAL_REFERENCE.pdf] [--pages 1,3]`. This saves actual page PNG/text/fonts and mechanical text/pixel differences, leaving visual_review pending. Open the PNGs with available image tools. Page indices do not establish semantic alignment across repagination.

Run a second fresh build into a different directory after final edits when time permits. Compare extracted PDF text/page count, label/citation resolution and source hashes, not just binary PDF hashes (metadata can differ). Record actual observed dependency versions via `\listfiles`, .log/.fls and font tools; do not call a listed package an observed version. Add `\listfiles` only when compatible and recorded. The script records hashes for staged inputs and local class/style assets and external recorder dependencies when available. Preserve bibliography/backend logs.

## Final delivery

Fill `/app/work/answers.json` with the case's real answers, file paths, evidence, status, uncertainty and changes in the exact requested structure. Reopen it. Evidence and change records can be separate JSON files referenced by the contract. New editable files must be under `/app/output`, with complete local dependencies and portable relative paths. Keep originals outside the deliverable, and leave no absolute private input paths as LaTeX dependencies. Add a short actual rebuild command/engine/version note; disclose missing environment fidelity.

```bash
python /skills/weekly-skill/scripts/delivery.py finalize --case /input/case.json --values /app/work/answers.json --out /app/output --build /app/output/build/build-report.json --evidence /app/work/evidence.json
```

Evidence is a JSON array of actual source objects described above. This checks exact case_id, all required fields, JSON Schema if supplied, file existence/hashes, supporting text quotes, and whether claimed success agrees with the build. A prose contract requires explicit Agent interpretation and manual checks; use `--manual-contract-checked` only after checking every requested field/type. It never maps generic guessed answers into fields or declares scientific correctness. Invalid delivery preserves the prior result/checkpoint and saves the rejected candidate; repair and finalize again. If jsonschema is absent, schema validation is explicitly unavailable, not reported as passed. Read delivery-validation.json and source checks before ending. Keep audit files separate if the original schema disallows extra fields.

900 seconds / 64 requests: batch independent reads, build before optional polish, save early, reserve the final 120 seconds for contract/artifact checks. Do not run development examples during official cases. Report unresolved items by file/line/page and concrete next action; no invented benchmark or baseline scores.

See README.md for installation, minimum usage, scope and licensing; examples/demo.py generates labeled development fixtures, not official answers.
