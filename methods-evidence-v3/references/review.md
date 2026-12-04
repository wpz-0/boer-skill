# Coverage and decision checks

Use the original case requirements as the acceptance criteria. This list helps detect omissions; it does not supply facts.

| Area | Evidence to seek | Checks that affect the manuscript |
|---|---|---|
| Method | Notebook, code/function, protocol, equations, run record | Dependency order; inputs/outputs; definitions; units; termination; selected path versus unused code; numerical stabilization or exclusions |
| Conditions | Effective config, CLI invocation, run/checkpoint metadata, instrument record | Code and data versions linked to this run; hardware and software; seeds; repetitions; fitting versus selection versus test; intended versus executed settings |
| Parameters | Actual config/key, code default and overrides, log line, author correction | Value, unit, application stage, search range versus final selection; literal, derived, absent, conflicting; rounding and unit conversions explicit |
| Data/samples | Dataset card, version/accession, manifest, preprocessing and filtering code | Unit of analysis; counts before/after exclusion; split sizes sum where exhaustive; group/time leakage; transformation fitted on permitted subset; access route and restrictions |
| Comparison | Baseline code/version, tuning logs, ablation records, raw repeats | Same material and selection rule; budget fairness demonstrated; metric definition/direction; paired versus independent design; repeats, aggregation, SD/SE/CI and uncertainty |
| Reproduction/limits | Environment lock, commit, executable commands, failed runs, scope of materials | Available versus tested command; hidden dependency; inaccessible resource; concrete affected scenario; unresolved requirement and consequence |

For physical experiments, establish apparatus/model and calibration, materials and purity, sample preparation, doses/units, times, environmental conditions, controls and independent replicates. For computation, establish equations/assumptions, domain/mesh, boundary/initial conditions, solver/time step/tolerance, convergence and conservation only when supported. For qualitative or observational work, establish recruitment/sample, inclusion/exclusion, measurement/coding protocol, adjudication and actual validity checks. Apply the relevant rows without imposing an unrelated domain template.

## Evidence decisions

- A YAML batch size of 32 and a log value of 64 can mean a CLI override, per-device versus total batch, a different run, or a conflict. Link stage/run/device count/accumulation before choosing. Do not infer the effective batch unless every multiplier is known.
- A seed in source code does not prove the run used it or guarantee deterministic execution. Identify the executed path and nondeterministic settings if provided.
- Equal dataset names do not establish equal versions, subsets or preprocessing. Separate a paper's reported dataset from the available local data.
- A count and ratio can be consistent after rounding without being exact. Explain rounding and denominators; do not “fix” an observed count to the expected ratio.
- A three-seed result is not a three-fold result. With fewer than two independent values, a sample SD is undefined. Missing trials cannot be imputed from a mean.
- A log saying “best checkpoint” does not identify the selection metric or selection subset. Test-set model selection changes the validity of the comparison.
- Limits should connect a documented assumption or evidence gap to an affected scenario. For example, missing subject IDs prevents a group-leakage check; it does not establish that leakage occurred.

## Source map and revision record

Map a prose paragraph or table cell to evidence IDs and original locators, not merely a bibliography entry. For each important claim give its assertion, location, scoped evidence, support status and (if derived) computation. For each factual edit preserve before/after text or anchored diff, why it changed, supporting IDs and confirmation status. A typo fix needs no invented experiment rationale.

For conflicts, retain all candidates and state what evidence would resolve them (effective run config, split checksum, author correction). For a confirmed override, record which candidate was selected and why; keep the rejected evidence visible. For missing values, ask the smallest useful question rather than asking the author to re-explain the whole experiment.
