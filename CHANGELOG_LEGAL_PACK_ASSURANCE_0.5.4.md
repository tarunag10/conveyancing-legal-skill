# Legal Pack Assurance 0.5.4 (1 December 2026)

- Corrected false-duplicate vulnerability: canonical target hash comparison and independent rehash of original and duplicate files under approved --source-root; rejects circular references, missing originals, hash mismatches, and path traversal.
- Added read-only `conveyancing-pack-ingest` that computes SHA-256 and optional PDF page counts without asserting any pages were reviewed.
- Added cross-document time-sensitive expiry checks and unit-by-unit evidence reconciliation for multi-unit sites. EPC expiry triggers an enquiry, not an automatic assertion that completion is unlawful.
- Upgraded email/schedule crosswalk to require material issue markers *and substantive text* in the actual draft artifacts. Added generated draft findings schedule (not fact-verified).
- Updated skill, launcher, schema, documentation, fallback host instructions, templates, and tests.
- Preserved existing plugin identity, audience, other skills and executable workflows.
- Python dependency remains standard library for validation; pypdf is optional for PDF page counts during ingestion.
- Limitation: semantic correctness of legal propositions, visual page review, legal source currency and actual transmission of attachments remain human responsibilities.
