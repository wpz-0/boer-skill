# RDF interoperability, v2

Both nanopubs.trig and nanopubs.jsonld represent the same offline RDF dataset: a head graph links one assertion graph, one provenance graph and one publication-info graph. The namespace np is http://www.nanopub.org/nschema#. Assertion content is a qualified proposition so a scoped, negative or tentative observation never becomes an unconditional positive domain fact.

Nanopublication/graph identifiers use http://purl.org/nanopub/temp/npHASH/ with named fragments. These are temporary local drafts, not published locations or trusty URIs. Proposition IDs inside canonical JSON remain stable local SHA256 URNs; RDF represents them with explicitly illustrative http identifiers. Source hash resources under example.org are local draft identifiers, not a claim of public hosting. The custom ex and relation vocabulary are local terms, not asserted registered ontology equivalences.

Provenance links the assertion graph to source evidence. Each evidence item keeps its exact quote, block, Unicode code-point start/end, role/type and source fingerprint. Physical pages are supplied only for actual PDF pages or verified page images; text/DOCX/HTML use page=null plus a logical locator. Bibliographic authors/year/version belong to source metadata. The actual curator label and generated UTC timestamp belong to publication info; no paper authorship is fabricated for the Agent.

JSON-LD has an embedded prefix context and named @graph objects; it needs no remote context fetch. With preinstalled rdflib, parse both formats into Dataset objects and compare their quads. Plain JSON with no context is never labelled JSON-LD. JSONL is one full record per line; nested CSV values are JSON strings. Invalid builds retain a repairable JSON result and omit both RDF serializations, preventing stale successful RDF from surviving a failed rebuild.

Design references checked on 2026-12-03:
- https://nanopub.net/docs/handbook/
- https://github.com/knowledgepixels/nanopub-skill/blob/main/SKILL.md
- https://github.com/Nanopublication/nanopub-py/blob/main/docs/getting-started/what-are-nanopubs.md
- https://www.w3.org/TR/annotation-model/
- https://www.w3.org/TR/prov-o/

No online publication, signing, key creation or network validation is performed. A parsed local dataset proves syntax and structure only. Semantic support, metadata correctness and claim scope require source-based review. No universal scientific novelty or official baseline gain is claimed.
