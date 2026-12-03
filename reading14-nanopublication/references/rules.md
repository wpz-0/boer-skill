# Atomicity, support and provenance rules

Atomic means one independently falsifiable relation under stated scope, not a short sentence. A tuple includes subject, predicate, object, population/material, condition/intervention/comparator, time, measurement, units, modality and polarity as applicable. Keep numeric uncertainty and sample size attached to that tuple.

Decision procedure:
1. Underline verbs/relations, then ask whether one component could be true while the other is false. If yes, split. A list of independent affected outcomes becomes separate units; a compound entity name or interval does not.
2. Restore omitted subjects and comparison groups from adjacent sentences, and cite that context. If restoration is ambiguous, do not guess.
3. Copy limiting phrases. “In cell line A under 5% O2” never becomes “in humans”. “May increase” never becomes “increases”; “did not significantly change” never becomes equality or absence of any effect.
4. “A increases X and thereby reduces Y” gives A→X and proposed X→Y, retaining the causal evidence grade. Do not assume the first observation proves the mechanism.
5. For every inference record each premise's source locator and a derivation. Distinguish author inference from curator inference. Evidence that A precedes B is insufficient to assert A causes B.

Minimal-sufficient evidence check: remove one clause/span; if the conclusion loses identity, comparison, direction, condition or unit, keep it or add the missing context separately. “p<0.05” alone, an entire article, an unrelated abstract, or a page number without a quote is not adequate. Adjacent prose, caption, table header and cell may jointly form a sufficient evidence set. Never concatenate unrelated snippets into a falsely continuous quote. Table locators specify label, row, column and footnote; figure locators specify panel, axis/legend, series and source page. Distinguish digitized estimates from printed numbers and retain uncertainty.

Controlled predicate registry (local namespace https://w3id.org/evidence-nanopub/relation/):

| Code | Direction and meaning | Cannot be silently substituted |
|---|---|---|
| increases | subject increases object within qualifiers | correlates_with |
| decreases | subject decreases object within qualifiers | inhibits mechanism |
| associated_with | association of subject and object, direction in qualifiers | causes |
| causes | intervention/mechanistic causal relation justified by evidence | temporal order |
| inhibits | subject inhibits object's activity/process | reduces expression |
| activates | subject activates object | upregulates abundance |
| has_value | subject has measured value object | difference between groups |
| outperforms | subject exceeds comparator on named metric/dataset | all settings |
| no_significant_difference | comparison failed significance criterion | equivalence/no effect |
| supports | source/model supports proposition, with basis | proves |
| contradicts | supplied source contradicts proposition under matched scope | simply different setting |
| reports | source reports a statement of unspecified relation | externally established truth |

V2 also accepts the following exact codes: uses_method, uses_material, evaluated_on, has_limitation, defines, underperforms, measures, has_property, part_of, instance_of, correlates_with, has_parameter, proposes. Preserve the original relation surface and entity direction; these are local controlled terms, not verified external ontology mappings. For has_value, put the reported estimate in qualifiers.value, with units and experiment/task/population conditions in separate qualifier fields. This lets same-scope differing estimates be flagged for conflict review. Evidence/paragraph location is provenance, not a scientific condition that can be used to hide a disagreement.

Use an exact external ontology predicate only after verifying its definition/direction from available documentation. Record labels and IDs separately; never invent an ontology mapping. Retain unmappable original relation wording in qualifiers with `reports` when necessary, explaining the limitation. The registry is not claimed as an established scientific ontology.

Confidence is evidence-assessment confidence, never a calibrated probability unless an explicit calibration exists. Use high/medium/low/unresolved plus concrete basis. High needs unambiguous direct evidence and reliable source reading; OCR ambiguity, indirect inference, missing context and version conflict lower confidence. Do not derive semantic confidence from string match, quote length, or a passed schema check.

Duplicates: exact same proposition, same subject/entity identity, direction, polarity, modality, qualifiers and source version may be merged after review. Preserve all evidence and merged_from IDs. Similar wording with different units, conditions, timepoints, versions or effect sizes is distinct. Contradictions are candidates until scopes are matched; retain both claims and explain disagreement instead of averaging.
