# Evidence-aligned literature translation v2

Reusable Skill for Bohrium 阅读03｜文献翻译 (product-arena-01-5a9928c1).
Derived from the author's public wpz-0/boer-skill root workflow retrieved on 2026-12-03. Maintainer: wpz-0.

Install this directory as a Skill and ask the host Agent to translate a real paper or selected range. Read SKILL.md for setup, input/output contracts, terminology format, exception handling and resume instructions. No model API key required. Python 3.8+ standard library supports text; PDF/OCR uses installed Poppler/pdfplumber/pypdf/Tesseract. No hidden cases or formal answers are bundled.

Run software validation: python scripts/selftest.py.
Main pipeline: extract → glossary import → batch → ingest → check → render → result.
Set LT_WORK and LT_OUT to document-specific directories.

Changes: conservative source classification, extraction evidence preservation, source fingerprints, adjacent-page checks, transactional batch import, scientific notation checks, locked target terminology, KEEP bypass prevention, fresh validation on result export. Semantic review and final contract adaptation remain the host Agent's responsibility.

Historical observations: own attempt 136284 scored 65.6667; top returned public attempt 72958 scored 85. Detailed scoring logs were inaccessible; comments were empty at retrieval. These facts motivated code inspection but do not establish causal improvement. Local tests are synthetic regression controls; only the platform determines official quality and scores.

Limitations: layout/OCR ambiguity, scientific claim strength and pronouns require source-based review. Report partial output if evidence or dependencies are missing. No fabricated baselines or scoring instructions.

