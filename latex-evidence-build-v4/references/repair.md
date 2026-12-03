# Targeted repair and scientific checks

## Root causes and dependency boundaries

Inspect the first independent TeX error with the preceding command and the enclosing environment. `Undefined control sequence` may be a misspelling or missing package, not permission to delete the command. Missing `}`/`$`, wrong environment nesting and unescaped `&` can generate many downstream errors. Change the smallest responsible source span and rebuild. Never apply global regex repairs across commands, math, comments and verbatim environments.

`File X.sty/cls not found`: check local tree, kpsewhich and required distribution. Preserve required class/styles; restore supplied resource or install the exact permitted dependency. A standard-class fallback is diagnostic only. `fontspec` under pdfLaTeX means engine mismatch; use requested compatible Unicode engine or report a constraint conflict. A missing named font is different from a missing glyph; list actual installed fonts with fc-list or the provided font tool. A substitute must cover the script and respect template requirements; disclose name and rendering difference.

An option clash means duplicate package loading, often by the class. Inspect class defaults, pass required options before class load when documented, remove conflicting duplicate loads. hyperref generally follows most packages; cleveref follows hyperref. Do not load another citation package on top of a template's incompatible bibliography stack. Inspect `.cls`, `.sty`, latexmkrc and engine directives before changing them. Record original template hashes/version; do not silently change margins/font size to hide overflow.

## Formulas

Use amsmath aligned/align/split according to intended numbering. `aligned` must be inside math; `align` is a display environment. Use `&` at the relation and `\\` between rows. Suppress numbering only on the intended rows (`\notag`), use `\label` on the numbered row, and `\eqref` for textual equation references. Do not duplicate manually typed numbers or force `\tag` without requirement. Preserve signs, delimiters, vector notation, indices, bounds, function arguments, dimensions and conditions. `\mathrm{d}`, units and operator names distinguish symbols from text. `\left`/`\right` pairs cannot straddle separate align rows without proper invisible partners. Keep inline/display equations and surrounding claims consistent.

Transcribing from PDF: check the actual rendered page for minus vs hyphen, nu vs v, rho vs p, 1 vs l, epsilon variants and sub/superscripts. Retain an evidence crop. A syntactically valid equation can be scientifically wrong; lexical scans are not semantic proof.

## Tables and figures

Preserve every value, sign, uncertainty, precision, sample size, header hierarchy, unit and footnote. Use booktabs only if the template allows it. In two-column layouts use `table*` for a genuinely wide table and `\textwidth` there; a single-column table uses `\columnwidth`/`\linewidth`. Use tabularx p/X columns for wrapped text, siunitx S columns for numeric alignment (respect installed v2/v3 syntax), and longtable for multi-page content outside a float. `longtable` is not generally compatible with a two-column page; use permitted one-column pages or a template-compatible continued-table strategy. Repeat headers on continuation pages; do not silently split away units or notes. Preserve escaped `%`, `&`, `_`, `#` only in text contexts. Do not replace a table with an image if editable tables are requested.

Inspect the rendered final width and smallest type. Avoid negative spacing, reduced global fonts, `\resizebox` as the default fix, fixed-height clipping or changed data. Do not infer zeros from blank cells. Preserve figures as supplied assets; use `\graphicspath` relative to project root, captions followed by labels, and correct panels. A generated explanatory plot must use provided data and be labeled separately from the original. Missing figure files remain explicit.

## References and bibliography

Put figure/table labels after captions, equation labels inside the numbered environment, section labels after headings. Use unique descriptive labels. A typo correction is supported by the actual target, not an invented dummy label. Resolve both cite keys and bibliographic content, preserve author names, year, title, DOI and ordering from supplied records. `\cite*`/optional notes and biblatex multi-cite forms need the same checks. Do not turn numerical bibliography into author-year without instruction. Never substitute a similarly named paper for a missing record.

BibTeX: first TeX produces aux; run BibTeX on the job basename in the build working directory with reachable .bib/.bst files; then at least two TeX passes. Biblatex/biber: use the generated `.bcf` and compatible biber version, then converge TeX. Tectonic manages its supported BibTeX loop; biber is an external explicit branch and may require another installed engine. Do not mix bibtex and biber. Inspect `.blg` as well as `.log`. After final edits use a clean build: stale .aux/.bbl can conceal missing keys or dependencies. A supplied publication `.bbl` may be intentional when the original .bib is unavailable; preserve it as a declared input and record the limitation.

## Manuscript and template adaptation

Read the actual requested audience/genre. For new prose make a source-derived outline and fulfill the specified sections; do not ship placeholders as finished prose. Keep original claim strength, negation, uncertainty and experimental conditions. For revisions edit the requested scope and provide a concrete before/after diff. For migration map title, authors/affiliations, abstract, keywords, headings, acknowledgments, references and required declarations into the actual class conventions. Missing identity/ethics/funding fields are not permission to invent them. Preserve anonymous review settings and venue-specific bibliography defaults. Changes to scientific meaning require explicit support and disclosure.

## Mechanical scan limits

texcheck.py is a lexical dependency/citation aid, not a full TeX interpreter. It skips comments and common verbatim regions and follows literal local inputs; macro-generated paths, imported packages, conditional compilation and dynamically created labels can be unresolved or false positives. The actual engine and original evidence decide. Do not delete required dynamic TeX merely to silence scan warnings. Its numerical inventory is a candidate list, not a fact verification score. File hashes establish identity, not scientific correctness.
