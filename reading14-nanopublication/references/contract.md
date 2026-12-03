# Canonical intermediate contract, v2.0

V2 workflow: `workflow.py prepare` creates a real source index, an exact candidate map, metadata draft and the original contract plan. `workflow.py build` resolves evidence `candidate_id` references into source/block/quote/offset fields before the same core audit. `workflow.py finalize` independently rechecks current source hashes and evidence, checks the actual case contract and writes the root case result. A user-authored contract-values JSON supplies task-specific fields; it does not certify semantic equality with canonical records, so the Agent must inspect every mapping.

V2 additions: `entity_mentions` optionally maps translated/abbreviated subject/object labels to exact source wording. `risk_reviews` records a code-specific accepted_with_reason decision and a substantive basis for a genuine false positive or documented conversion; reviewed findings remain visible. `minimality_basis` on a long evidence item explains why it cannot be shortened. The allowed relation set is enumerated in SKILL.md and `np.py::RELATIONS`. Both negative signs and percentage markers participate in numeric comparisons. Character selectors refer only to stored extracted text, never original PDF bytes.

PDF page is the physical 1-based page. For text, DOCX and HTML, page is null when physical layout is unknown; locator identifies a logical unit/block, while unit_index is internal to extraction. Candidate block IDs may start with p1 even when page is null; never reinterpret that prefix as a physical page. DOCX tables retain logical row/cell order but not inferred page layout.

Actual case output_contract takes precedence. These helper fields are an intermediate representation; adapt explicitly when required. JSON UTF-8, finite numbers, null for unknown metadata, no markdown around machine JSON.

`index` produces `{schema_version,sources:[{id,path,sha256,metadata,blocks:[{id,page,kind,text,locator,extraction}]}]}`. PDF physical pages are 1-based; printed page numbers belong in locator. Block character indices count Python Unicode code points in the stored text, 0-based and end-exclusive. They are **not PDF byte offsets**. Whitespace is preserved in indexed text; source file hash makes version changes detectable. JSON inputs are read as text (JSON Pointer can be put in locator after review); HTML/XML should first be converted with the host tools while preserving original file/hash.

Supply metadata on index with `--metadata meta.json`, keyed by resolved source path, filename or index source id. Supported keys: title, authors (array), year (integer/null), doi, url, version, license. Empty unknowns remain null/[] and get missing reasons; never manufacture author/year/version. If provenance information exists elsewhere in the supplied files, read it before declaring missing.

`claims.json` contains case_id, claims array, optional uncertainties/change_log. Each claim has:

| Field | Type / definition |
|---|---|
| id | optional original case claim identifier; generated content ID is separate |
| text | self-contained single scoped assertion |
| subject, object | nonempty strings; retain exact entity labels, units and comparison |
| predicate | code in rules.md |
| polarity | positive / negative |
| modality | asserted / tentative / hypothetical |
| qualifiers | object for population, condition, comparator, time, metric, value, units, CI, method, version etc; keep all relevant constraints |
| status | supported / inferred / insufficient_evidence / conflicting / unresolved / source_unavailable |
| evidence | array described below; empty only for unavailable/insufficient/unresolved items |
| confidence | `{level: high/medium/low/unresolved, basis: concrete explanation}` |
| review | `{subject,relation,direction,scope,strength,minimality: true/false, basis: source-specific reasoning}`; all true needed for supported/inferred |
| derivation | required explanation for inferred; identify author vs curator inference and premises |
| source_ids | source metadata references; tool can derive these from evidence |
| merged_from | optional retained IDs of manually merged exact duplicates |
| conflicts_with | optional IDs of conflicting records with scope explanation in uncertainties |

Each evidence item: `{source_id,block_id,quote,role,type,start?,end?}`. role = supports / context / contradicts. type = direct / indirect. The tool binds quote to exact text and adds `start,end,prefix,suffix,page,locator,source_sha256`. Exact duplicates in a block need explicit start/end to disambiguate. Context or contradicting evidence cannot on its own qualify as supporting evidence. Inferred records require supporting indirect evidence and derivation. A conflicting status must retain conflicting evidence or explicit conflict explanation.

Example input is explicitly illustrative, not a scientific result:

    {"case_id":"toy","claims":[{"id":"C1","text":"In the toy experiment at 300 K, A reduced response X from 8 to 5 mV.","subject":"A","predicate":"decreases","object":"response X","polarity":"positive","modality":"asserted","qualifiers":{"temperature":"300 K","reference":"8 mV","value":"5 mV"},"status":"supported","evidence":[{"source_id":"SOURCE_ID_FROM_INDEX","block_id":"p1-b1","quote":"EXACT SPAN FROM YOUR ACTUAL INDEX","role":"supports","type":"direct"}],"confidence":{"level":"high","basis":"Direct measurement with group and unit retained."},"review":{"subject":true,"relation":true,"direction":true,"scope":true,"strength":true,"minimality":true,"basis":"A, X, temperature and both measurements verified in the bound block."}}]}

Do not copy the illustrative quote or identifiers. `build` outputs canonical result.json, claims.jsonl, claims.csv, nanopubs.trig, validation.json. Result includes case_id, status, assertions, sources, uncertainties, change_log, validation. Validation = mechanical findings + recorded Agent reviews; it cannot determine scientific truth. verify recomputes validation from files and bound evidence; it ignores a caller-supplied prior pass flag. Hash mismatches fail. Edit the claims and rebuild rather than editing generated evidence offsets to conceal a failure.

`add-block --index INDEX --source-id ID --text TRANSCRIPT.txt --page 2 --locator 'Table 1, row A, column response, footnote a' --method 'ocr+visual-review' --review 'Compared row/header/unit against page image'` appends a visibly labelled derived block. Keep OCR/transcript files and page previews with final runtime artifacts when requested. The tool records their hash and path and checks them on verify. Agent review is still required for source-image fidelity.

Status: success only if all requested records are supported/inferred and checks pass; partial if any record missing/unresolved/invalid; unable_to_determine if there are no usable records. Adapt to the official status enum while retaining reasons.
