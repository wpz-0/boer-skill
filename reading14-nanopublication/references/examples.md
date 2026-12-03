# Twenty synthetic assertion exercises

These are authored toy sentences for learning and software checks, not real papers, the official three cases, or measured scientific findings. `scripts/selftest.py` constructs them in a temporary directory, indexes them, creates records and verifies round trips. Its semantic review fields apply only to these deliberately authored controls. Never reuse their review basis or answers for a real case.

| # | Synthetic source sentence | Atomic record / retained scope |
|---|---|---|
| 1 | At 300 K, sample A had a density of 2 g/cm3. | A → has_value → density 2 g/cm3; temperature 300 K |
| 2 | At 350 K, sample A had a density of 1.9 g/cm3. | Separate from #1; different temperature |
| 3 | In cells C, treatment T decreased marker M relative to vehicle at 24 h. | T → decreases → M; cells, vehicle, time |
| 4 | In cells C, treatment T increased viability relative to vehicle at 24 h. | A separate outcome from #3 |
| 5 | In cohort Q, exposure E was associated with outcome O after adjustment for age. | associated_with; cohort, covariate; no causal upgrade |
| 6 | In randomized toy trial R, intervention I caused a reduction in response Y relative to control. | causes; trial design and comparator retained |
| 7 | Under assay B, compound D inhibited enzyme Z. | inhibits; assay B |
| 8 | Under assay B, compound F activated receptor Z. | activates; do not confuse enzyme Z and receptor Z |
| 9 | On dataset J, model H outperformed model G on accuracy by 2 percentage points. | H → outperforms → G; dataset, metric, absolute difference |
| 10 | Under setting K, groups A and B showed no significant difference in survival. | no_significant_difference; not equivalence |
| 11 | In culture N, compound V did not increase signal S. | increases with negative polarity; culture N |
| 12 | Under condition L, method P may increase sensitivity. | tentative modality retained |
| 13 | If assumption A holds, the model predicts that B could decrease C. | hypothetical, conditional prediction |
| 14 | At 10 min, group U had a mean response of -0.5 mV (95% CI -0.8 to -0.2). | mean, sign, units, interval, time attached |
| 15 | At pH 7, catalyst W had a rate of 3e-5 mol/s. | exponent and condition preserved |
| 16 | In the toy experiment, protein P increased transcript X. | increases abundance, not activates function |
| 17 | In the toy experiment, protein P decreased transcript Y. | second independent outcome; no causal chain invented |
| 18 | The toy authors report an association between X and Y in subgroup Z only. | associated_with; subgroup and attribution |
| 19 | The toy model supports hypothesis H under boundary condition B. | supports, not proves; boundary condition |
| 20 | In sample R, treatment N decreased signal S compared with untreated R. | direction and comparator retained |

Practice questions: Which two conditions distinguish records 1 and 2? Why do 3 and 4 need two units? Why is record 5 not causes? Why is 10 not equality? Which part of 13 is a condition and which is modality? Which source evidence is needed to distinguish enzyme Z from receptor Z? Why must 14 retain the confidence interval? How would the answer change if 18 omitted “only”? These are teaching exercises; no claim of baseline/Skill performance is made.

Minimum invocation uses an actual indexed block ID and its exact quote. The selftest exposes `make_fixture(directory)` for offline demonstration, while the normal runtime reads the supplied papers. The tests inspect 20 export records and reject wrong offsets, stale files, fabricated quotes, context-only support, unknown predicates, lost review, incomplete inference and silent RDF replacement after validation errors.
