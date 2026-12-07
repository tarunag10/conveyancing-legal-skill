# Initial enquiries generator

Add the module at `src/conveyancing_skill/initial_enquiries.py` in the repository. Install the existing `documents` extra or run with python-docx installed. Use the master prompt with the canonical skill and an approved pack to prepare the evidence review. The module takes structured JSON. It makes no network calls and does not interpret PDFs, infer questions or determine whether a legal issue has been resolved.

```sh
PYTHONPATH=src python -m conveyancing_skill.initial_enquiries \
  examples/initial_enquiries/freehold/Reviewed_Input.json --output ./draft-revision-01
PYTHONPATH=src python -m unittest discover -s tests -v
```

Use the generator after the purchase-pack review and before authorised issue. Where appropriate, use the existing pack-ingest tool to obtain document IDs. Bring over the IDs, reviewed status, current version and sharing scope after checking originals. The generator does not assume an ingested document has been reviewed. The three Markdown templates in the repository remain reference points. A suggested canonical workflow entry is “For initial purchase enquiries, use the master prompt in templates/INITIAL_ENQUIRIES_MASTER_PROMPT.md and generate the draft via python -m conveyancing_skill.initial_enquiries.”

| Output | Contents |
|---|---|
| Enquiries_Raised.docx | Draft Word table with continuous enquiry numbers, subject headings and approved-to-preview citations. The recipient fields are blank. |
| Internal_Evidence.md | Review coverage, document inventory and issue-linked evidence, including gaps, tasks and contract constraints. |
| Enquiry_Tracker.json | Stable IDs, displayed numbers per draft, issue status, replies, documents, referrals and reviewer decisions. |

The examples are the input contract as well as working demonstrations. For coverage use each subject from GROUPS once, with status and explanatory note. For issues use stable unique IDs, subject, kind, summary, risk, recipient, next action and sources. Sources contain document ID, exact locator, attributable fact, weight and optional seller-safe external locator. The document list carries name, version, review status and visibility. A seller enquiry needs a safe anchor. An answered issue is omitted from the Word table. Duplicate wording is rejected after normalisation. Review semantic duplicates manually. Document status and supplied locators are assertions from the reviewer. Compare them with the originals before use.

## Record replies

Edit the private tracker for the issued revision. Record actual issue date in `sent_on`. Append to `replies`, for example `{"received_on":"2026-12-10","from":"Seller's solicitors","answer":"Copy transfer supplied","supporting_documents":[{"document_id":"D-04","locator":"p. 2, clause 4"}]}`. Add D-04 and the document version to the tracker inventory. Set status to `evidence_received`, assess the reply against the original issue, and record unresolved points. Record any referral with recipient, authority, date and actual decision. Only an authorised reviewer records acceptance or closure in `reviewer_decisions` with reviewer, date, decision and reasons. Maintain replies and decisions as append-only records in the approved matter system. Tracker updates are manual, so coordinate concurrent edit access using that system. Keep earlier issued trackers and their displayed numbers when drafting revisions. Stable issue IDs link revisions, and numbers can change across drafts. Copy over the history by ID through a reviewed handoff.

## Review and confidentiality

Verify operative contract, title, current law, lender instructions and confidentiality before issue. External rendering uses matter particulars, enquiry text and explicitly shareable locators. A reviewer must still check those fields for inadvertent disclosure. Review pending stays explicit and independent of evidence or approval. Read-only references include [HMLR official copies](https://www.gov.uk/guidance/land-registry-portal-how-to-request-official-copies), [publisher CPSE index](https://uk.practicallaw.thomsonreuters.com/6-502-2923), [RICS Common Auction Conditions](https://www.rics.org/content/dam/ricsglobal/documents/standards/March_2018_Auctioneers_Selling_Real_Estate_7th_Edition.pdf#page=27), and [SRA confidentiality guidance](https://www.sra.org.uk/solicitors/guidance/confidentiality-client-information/). The lot terms control the particular auction. Check current sources at point of use and record any limits.

Keep matter inputs and outputs in approved private storage outside version control. Retain the synthetic packs only in the reusable examples. The Word design follows the accessible text and table structure from the two precedents. Exact visual styling could not be verified from the versions available for inspection.
