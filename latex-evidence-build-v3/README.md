# LaTeX Evidence Build 3.0

Agent Skill for Bohrium 写作13: real scientific writing/repair, template-preserving project delivery, structured diagnosis, fresh compile convergence, source checks and exact case-contract completion. Python 3.10+; standard library for scanning/building; optional jsonschema for full schema validation and PyMuPDF or Poppler for PDF checks/rendering. Use the evaluation image's declared TeX/fonts. No paid service, model key or network is required by the Python scripts. Tectonic resource download, when selected without --offline, follows its own configuration.

Install by copying this directory to the Agent's Skill location and reading SKILL.md. On the evaluation platform the installed path is /skills/weekly-skill. Do not run the examples in place of an actual task.

```bash
python scripts/texcheck.py scan path/to/project --out scan.json
python scripts/texcheck.py build path/to/project --main main.tex --engine xelatex --out path/to/build
python scripts/texcheck.py log path/to/build/main.log --out diagnosis.json
python scripts/delivery.py prepare --case /input/case.json --input /input --out /app/output
# Agent writes the actual editable manuscript and contract-shaped answers.json.
python scripts/delivery.py finalize --case /input/case.json --values /app/work/answers.json --out /app/output --build /app/output/build/build-report.json --evidence /app/work/evidence.json
```

CLI exit 0 means the named mechanical operation passed; build exit 2 means missing software, compile failure or unresolved convergence; delivery exit 2 means validation failed. Inspect JSON reports, not just exit codes. A successful compile does not guarantee template compliance, accurate science or acceptable layout. The Agent must read the original materials and inspect actual rendered pages.

Development verification: `python examples/demo.py --out ../latex13-validation`. It generates its own labeled small inputs, tests distinct failure boundaries and attempts real installed TeX builds; no formal cases or prepared formal outputs are included. Real build reports and previews belong outside the submission tree. Development host: Python 3.14.4, Tectonic 0.17.0+20260731 using the pinned 2022.0r0 resource bundle. The base regression completed 34/34 checks, including two real clean builds, identical rendered-page pixels and an actual undefined-command failure. Offline cold-cache attempts correctly failed; after caching standard resources the real builds passed. Manual pdfLaTeX/XeLaTeX/LuaLaTeX and external BibTeX/biber branches are implemented but were not locally exercised on this host. See the separately produced verification.json for exact observations. No official score or model quality gain is claimed by this repository. Local controls compare mechanical detection, not baseline/Skill Agent scientific performance.

Limits: lexical scanning cannot expand arbitrary TeX macros/conditionals. Dependency graphs and number lists are candidates. Build uses a fresh project copy; generated aux files are excluded, while intentionally supplied .bbl is preserved. Unsafe shell escape is disabled. Restricted/no TeX installations return honest partial results. Full schema checks require jsonschema; unavailable validation remains explicit. Quoted PDF evidence uses native text only; OCR/visual transcriptions need separate Agent verification and are not automatically certified. Font/package versions depend on actual .log/.fls/tool evidence. Cross-engine PDF identity is not promised.

Method: couple source identity and change diffs with root-cause diagnostics and auxiliary-state convergence. Keep task semantics, engine success, visual checks and contract validity as separate evidence. Official scoring runs its own fixed cases; packaged examples are only interface and regression demonstrations.

Primary references consulted 2026-12-03: [latexmk on CTAN](https://ctan.org/pkg/latexmk), [Tectonic documentation](https://tectonic-typesetting.github.io/en-US/), [LaTeX project documentation](https://www.latex-project.org/help/documentation/), [biblatex](https://ctan.org/pkg/biblatex), [amsmath](https://ctan.org/pkg/amsmath). Original implementation; no third-party source copied. Project code/instructions are MIT licensed (LICENSE.txt); TeX engines, fonts and packages retain their upstream licenses and are not bundled. Version 3.0, maintained with minimal redistributable regression fixtures. Report defects with actual engine/version, minimal input, argv, observed diagnostic and expected behavior; never include credentials or private manuscripts.
