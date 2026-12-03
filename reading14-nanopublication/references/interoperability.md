# Export and standards

The helper emits local draft RDF datasets in TriG syntax. Each nanopublication has four named graphs: head, assertion, provenance and publication info. Head uses `http://www.nanopub.org/nschema#` with hasAssertion, hasProvenance and hasPublicationInfo. Provenance uses PROV-O; evidence selectors preserve exact quote plus code-point start/end and a file hash. Publication info identifies the actual curator supplied with `--creator` and actual generated UTC time, not the paper's authors/year. The optional `--license` refers to generated records, never silently relicenses source text. Respect source redistribution limits and quote only minimum necessary spans.

Assertion graphs contain qualified proposition resources with subject/relation/object labels, polarity, modality and a JSON qualifier literal. They do not assert an unqualified positive domain triple for a negative, tentative or conditional finding. Local relation URIs are vocabulary terms, not verified mappings to established ontologies. Draft URNs are content-based local identifiers, not standard trusty URIs or network signatures. Unsupported/conflicting records remain labelled draft records; do not advertise them as established findings.

TriG parsing can be checked with installed rdflib: `Dataset().parse('nanopubs.trig',format='trig')`; JSONL is one complete canonical record per line; CSV serializes nested structures as JSON strings. No rdflib dependency is required to run the exporter. If a case requires JSON-LD, use the requested context and validate it, without assuming that ordinary JSON is JSON-LD. Network publication, signing, trusty-URI generation and identity management are outside this local workflow unless explicitly requested.

Authoritative design references, checked 2026-12-03:
- Nanopublication Association: https://nanopub.net/docs/handbook/ and https://nanopub.net/docs/guidelines/
- Nanopublication Python project: https://github.com/Nanopublication/nanopub-py/blob/main/docs/getting-started/what-are-nanopubs.md
- W3C Web Annotation Data Model (quote/position selectors): https://www.w3.org/TR/annotation-model/
- W3C PROV-O: https://www.w3.org/TR/prov-o/

Innovation claim is limited: combining exact source-hash/quote selectors, a scoped tuple identity, transparent semantic-review dimensions and qualified RDF export is a practical workflow improvement. It does not establish novelty over all existing systems or measured gain over the official baseline. Only platform paired runs establish official gain.
