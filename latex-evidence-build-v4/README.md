# LaTeX Evidence Build 4.0

Reusable Agent Skill for actual scientific LaTeX writing, revision, template migration and reproducible compilation. Read SKILL.md; optional helpers reduce mechanical work while the Agent completes the real manuscript. All scientific content comes from the actual case materials. No official test cases, prepared formal answers, generated PDFs, model keys or binary dependencies are bundled.

Python 3.10+. Standard library covers inventory, safe ZIP extraction, scanning, build control, hashes and diffs. Existing TeX engines/fonts come from the actual runtime manifest. Optional jsonschema checks full JSON Schema; optional PyMuPDF (or Poppler for extraction) supports native PDF evidence/rendering. Missing optional tooling must not erase authored content or replace the task with setup work.

```bash
python scripts/project.py --input /input --work /app/work --out /app/output --case /input/case.json --resources ACTUAL_resources.yaml
python scripts/texcheck.py build ACTUAL_PROJECT --main ACTUAL_MAIN.tex --engine xelatex --out /app/output/build
# If needed: --engine-path /actual/bin/xelatex --bib-path /actual/bin/biber --working-dir .
python scripts/pdfcheck.py ACTUAL_BUILT.pdf --out /app/output/previews
python scripts/delivery.py finalize --case /input/case.json --values /app/output/result.json --out /app/output --build /app/output/build/build-report.json
```

Use actual paths/engine and exact required deliverable names. project.py prepares real materials; it does not write scientific answers. Every build creates a fresh run-NNNN and updates the stable report; repeated commands after repairs are supported. Logs, staged projects and prior reports remain intact. Nested main files run from their own directory by default; --working-dir handles root-based projects. Build directories inside source projects are excluded from discovery/copying. Required engine/tool paths need not be on PATH.

Finalization always saves all actual supplied answer content, including partial work. Invalid candidates are retained separately; unsupported success can be downgraded to partial when the contract allows it. Actual audit failures remain visible and must be repaired. A prose contract or unavailable schema library is recorded as manual validation pending, not a reason to replace the manuscript with an empty checkpoint. Check exact schema fields and types; never infer scientific answers from key names.

## Evidence for changes from v3

The user's prior official submission 139416 received **57/100**. The public feedback only says partial completion; detailed per-case scoring logs are restricted by the platform to challenge owners/collaborators/admins. The following are reproduced implementation defects and local improvements, not a claimed reconstruction of hidden grading decisions:

- V3 rejects a second invocation with the documented build directory. V4 records another clean run, preserves history and exposes the latest report.
- V3 leaves an early empty result.json when an audit fails, while actual answers remain in candidate-result.json. V4 preserves those actual answers in the main result and separately reports errors.
- V4 adds explicit runtime executable paths, nested-main cwd handling, source-internal build exclusion, bibliography detection in included .aux files, safe ZIP/material preparation, and field-descriptor/schema handling.
- Instructions prioritize full requested prose and exact deliverable paths, with concrete formula/table/citation/template recipes. Auditing is an aid to task completion.

## Reproduce development controls

```bash
python examples/demo.py --out ../latex13-v4-validation-base --engine tectonic --offline
python examples/regression_v4.py --out ../latex13-v4-validation-extended --offline
# Optional old-version behavioral comparison and an actually installed CJK font:
python examples/regression_v4.py --out ../latex13-v4-validation-extended --baseline ../latex13-v3 --cjk-font SimSun --offline
```

Measured development host: Python 3.14.4, Tectonic 0.17.0+20260731 with 2022.0r0 resource bundle. **34/34 base controls and 30/30 extended controls passed**, including actual English/CJK PDFs, editable tables and aligned equations, source provenance, output preservation, nested projects, repeated repair builds, literal manifest paths with spaces, and safe archive handling. Actual PDF pages were rendered and manually inspected. The CJK run used the installed SimSun font; that font choice is a development-host detail, not a requirement for user projects.

Two extended controls inject standard-engine/BibTeX/biber responses to test scheduling and included-.aux handling. Those are protocol simulations, explicitly labeled in verification.json. They are **not** native pdfLaTeX/XeLaTeX/LuaLaTeX/BibTeX/biber builds. Real engine validation here used Tectonic. These counts are development checks, not official fixed-case scores or a baseline/Skill Agent quality-gain measurement. The platform performs its own evaluation. No score improvement is promised.

## Scope, limits and maintenance

Lexical TeX scans cannot expand arbitrary macros/conditionals. Numerical and formula/table deltas are review candidates, not semantic equivalence proofs. Compiler success, reference convergence, template compliance, scientific fidelity and visual review remain separate. PDF text/quote checks cannot certify OCR/visual transcription. Source hashes establish identity only. Missing classes/fonts/packages must be diagnosed against actual requirements; diagnostic template fallbacks cannot claim compliance.

Exact template and dependency versions follow actual logs, .fls, local class/style hashes and font discovery. Clean builds disable shell escape. No paid service is needed. Third-party engines/packages/fonts retain their upstream licenses and are not redistributed. Original code/instructions use MIT (LICENSE.txt). See references/repair.md and references/recipes.md for targeted procedures.

Primary references: [LaTeX documentation](https://www.latex-project.org/help/documentation/), [latexmk](https://ctan.org/pkg/latexmk), [amsmath](https://ctan.org/pkg/amsmath), [biblatex](https://ctan.org/pkg/biblatex), [Tectonic](https://tectonic-typesetting.github.io/en-US/). Defect reports should provide a redistributable minimal input, actual engine/version, expected result, observed log and image; exclude credentials and private manuscripts. Version 4.0, 2026-12-03.
