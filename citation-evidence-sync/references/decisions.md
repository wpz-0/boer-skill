# Identity and claim decisions

Keep an immutable record snapshot, original key, source path and SHA256. Normalize DOI by removing resolver/prefix/outer whitespace, percent-decoding and case-folding; retain the original spelling. Do not strip legal internal punctuation to force agreement. Recognized DOI punctuation and prose punctuation can be ambiguous: flag malformed/trailing values for review.

Automatic equal-DOI groups are blocked by different normalized titles, different explicit years, conflicting first-author families or different explicit types. Missing fields may be filled from another record with field-level provenance, but a populated value is never overwritten without a change record. Different authorship lists, volume, pages and venues are reported as field conflicts even where identity is plausible. Equal title/year/authors without DOI is a candidate requiring human/Agent review; common titles and surname collisions are unsafe. A confirmed translated-title match needs a shared identifier or publisher/catalog evidence. A preprint and journal article are related versions until the task's version policy and real content justify a merge. Corrections/retractions remain distinct records.

Reference verification matrix example (schema illustration, not a formal case result):

| Key | Existence | Metadata | Claim support | Source | Action |
|---|---|---|---|---|---|
| arbitrary-key | metadata-only | title conflict | unresolved | actual library record | retrieve original or retain warning |

For claim support check the actual sentence rather than the whole paragraph. Preserve polarity, studied population, conditions, uncertainty, comparison group, magnitude and causal/associational distinction. Do not broaden an in-vitro result to clinical efficacy, a benchmark score to universal superiority, or an abstract's tentative statement to established fact. For partial support, narrow the sentence or cite an additional source with evidence. Contradictions require explicit discussion, not citation deletion to hide the issue.

Record exact excerpts only when observed in actual files; include the physical PDF page separately from printed page labels. A DOI endpoint, title similarity, identifier checksum, successful converter run or source-file hash does not establish claim entailment. A network outage never establishes fabrication. If metadata verification and scientific support differ, keep both states.

Repeated running must preserve original inputs. Persist stable canonical keys, explicit aliases and manual decisions; do not make representative selection depend on input ordering. Numeric order derives from final reading order, not the library's row order. Bibliography-only records remain in the cleaned library and in the uncited list. Deleted citations must not survive in the cited list. Same-author/same-year author-year suffixes must agree in both places and all affected cross-citations.
