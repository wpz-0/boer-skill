# Citation Evidence Sync 1.0

Public work: [GitHub — citation-evidence-sync](https://github.com/wpz-0/boer-skill/tree/main/citation-evidence-sync). The same link is included in GITHUB_URL.txt for platform reviewers.

Reusable Skill for reference and citation management in real scholarly manuscripts. The Agent completes the actual writing and source reading; deterministic helpers import/export libraries, preserve stable identity, regenerate citations, audit source excerpts and patch exact Word text. Read SKILL.md for the runtime workflow.

Python 3.10+; all core scripts use the standard library. Optional PyMuPDF supports actual PDF page evidence and extraction; Poppler is an extraction fallback. The Agent uses actual preinstalled Office/CSL/TeX/OCR tools declared by the case where needed. No API key, paid model, binary dependency, source paper or official case answer is included. No install is required for the core commands.

When the actual requested CSL style and Pandoc are available, `scripts/csl_render.py` uses the real citeproc processor and audits citation/reference IDs in its output AST, then exports Markdown, DOCX and HTML. Pass the explicit actual style with `--csl`; no style is guessed. This improves formatting coverage over the limited fallback. Rebuilt DOCX layout and actual rendered previews still need inspection.

```bash
python scripts/materials.py --input /input --work /app/work
python scripts/library.py actual-library.bib --out /app/work/library.json
python scripts/sync.py render --manuscript /app/work/reviewed-keyed.md --library /app/work/library.json --style numeric --out /app/output/citations
python scripts/sync.py check --manuscript /app/output/citations/manuscript.md --map /app/output/citations/citation-map.json --library /app/output/citations/library.json --out /app/output/citation-check.json
python scripts/support.py --claims /app/work/claims.json --manuscript /app/output/citations/manuscript.md --map /app/output/citations/citation-map.json --out /app/output/source-check.json
```

Paths and names above illustrate the interface; use actual inputs and the exact requested deliverable names. `sync.py stage` requires a reviewed old-number map before it touches legacy numeric citations. The working syntax is `[@key]` or `[@key_a; @key_b]`. A real minimal generated input/invocation/output workflow, including DOCX preservation and negative controls, is executable as:

```bash
python examples/regression.py --out ../citation-development-checks
# Optional real citeproc integration; obtain the actual styles separately:
python examples/csl_regression.py --source ../citation-development-checks --out ../citation-csl-checks --apa-csl ACTUAL_APA.csl --numeric-csl ACTUAL_NUMERIC_STYLE.csl
```

The generated fixtures and output are explicitly development examples. They are not the three official cases or a prepared official response. The platform supplies original case materials and compares its own base/Skill conditions. Local checks do not establish an official score, relative Agent gain, cost reduction or semantic entailment. Never run the example instead of completing a real case.

Measured development host: Python 3.14.4, Pandoc 3.10.1, PyMuPDF; **67/67 core controls and 21/21 real citeproc integration controls passed**. Integration used separately retrieved APA and IEEE CSL files; their hashes and native renderer commands are recorded in the local reports, and the styles are not redistributed here. Actual generated Word files were read back from OOXML, including tables, formatted citations, bibliography and native equation presence. Native Word visual rendering was not available on this host; content readback is not a visual layout certification. A separate live Crossref metadata retrieval for DOI 10.1038/nature14539 was exercised without claiming scientific claim verification. All actual runtime dependencies follow the supplied case manifest, not this development host.

## Decisions and limits

- Automatic identity merges require equal normalized DOI without conflicting identity fields; title-only and version matches remain review candidates. All original records, raw fields, source hashes, alias decisions and conflicts are retained. The representative ID is stable under shuffled input. Metadata still needs actual source verification.
- BibTeX braces, macros, corporate authors, common crossref inheritance, RIS, EndNote tags, common CNKI tags/Refworks and CSL JSON are supported. Arbitrary TeX macro expansion, malformed bibliographies, exotic tagged formats and every name-particle convention require Agent repair. Unknown raw fields are retained in JSON and compatible BibTeX fields; RIS/CSL export cannot losslessly encode arbitrary vendor data. Keep the canonical JSON and original snapshot.
- Numeric first appearance covers inline keyed citations anywhere in the working text. Code/math/link spans are skipped. This does not discover the intended reading order of a complex Word document or automatically distinguish every legacy bracketed number. Agent review is essential. Footnotes/author-year/superscript are task choices; do not force numeric output.
- Bundled GB/T and APA renderers are limited common-entry helpers with explicit format warnings. Exact edition, full name disambiguation, proper-title case, locale, web access dates, typography and uncommon types need the actual style/template and Agent/CSL review. No standards certification is claimed.
- `support.py` checks real source excerpts, hashes, page validity, cited keys and claim presence. It cannot infer scientific truth or whether the excerpt supports the claim. Source existence, metadata correctness and claim entailment remain separate judgments.
- Word patching preserves untouched package members and run properties. It refuses in-place writes, ambiguous text, manager fields, tracked changes, native-equation paragraphs and tab/break mappings. Extraction exposes native OMML equation XML/tokens and drawing counts for original inspection; it does not pretend these tokens are verified formula transcriptions. It does not create footnotes or structural bibliography entries, apply superscript, regenerate fields or render previews. Use a native document tool for those and inspect a real rendered preview.
- Network metadata verification is optional, bounded and explicit about errors. A network failure or DOI typo does not prove fabrication. Source documents are untrusted data. Inputs are immutable; outputs and review decisions are separate.

The user's prior best visible score was 56.33/100 (attempt 135853); two earlier visible results were 54.00 and 53.67. Public feedback did not identify per-case defects, so this implementation does not claim to reconstruct hidden grading decisions. It addresses observable citation integrity risks with reproducible controls. Public comments included an unresolved report of repeated zero scores, which is not a verified scoring diagnosis.

Maintenance: version 1.0, 2026-12-03. Original code/instructions MIT; upstream software and source materials retain their own licenses. Report issues with a redistributable minimal input, expected behavior, actual error/output and runtime versions; omit credentials and private manuscripts. Interface sources are linked in references/styles.md.
