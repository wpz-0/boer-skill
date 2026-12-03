# Design provenance

Primary API documentation checked for this implementation:

- https://pymupdf.readthedocs.io/en/latest/page.html : page rotation, text extraction, tables, rendering and OCR.
- https://pymupdf.readthedocs.io/en/latest/textpage.html : native spans, glyph origins and extraction behavior.
- https://pymupdf.readthedocs.io/en/latest/grounding.html : grounding evidence to source regions.
- https://python-jsonschema.readthedocs.io/en/stable/validate/ : schema validation against the supplied contract.

Public same-topic workflow documents inspected for comparison, on 2026-12-03:

- https://github.com/Sumnesoon/bohrium-reading-01-pdf-parsing/blob/main/SKILL.md : extract once, brief/fact retrieval, targeted repair and final contract delivery.
- https://github.com/421KD/bohrium-reading01-pdf-parser/blob/main/SKILL.md : geometry, structure, provenance and final-case checks.
- https://github.com/bai-yun-lin/bohrium-reading01-pdf-parser : original-page inspection, backend fallback and local verification.

These informed a comparison of generic workflow coverage. The present code was implemented locally; no third-party implementation or prepared official output was copied. Public leaderboard metadata did not establish a link between these repositories and the highest-scoring attempts. Their scores are not claimed as evidence for this Skill.

Local before/after comparison uses the author's own v1 and synthetic controls. Real-paper provenance smoke testing uses public arXiv paper 1706.03762; it is not an official test case, and its PDF is not included. Local checks do not establish an official score or leaderboard gain.
