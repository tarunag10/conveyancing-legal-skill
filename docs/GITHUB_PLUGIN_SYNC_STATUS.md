# ChatGPT plugin / GitHub synchronization

**Historical inventory snapshot:** 24 November 2026  
**ChatGPT plugin at historical snapshot:** EW Conveyancing Legal v0.4.4 (`plugins_6ae7e06cd0b48191be31abcdb78d6aa1`)  
**GitHub repository:** `tarunag10/ew-conveyancing-legal` (renamed from `tarunag10/conveyancing-legal-skill`)

## Full file inventory reconciliation

The published ChatGPT plugin has **252 packaged files**. All 252 are present in this GitHub tree at the same relative paths, including **65 reusable DOCX templates**. The 58 notices/searches worksheets and 7 commercial lease/gift deed masters are committed as **actual Word binaries**, not base64 text, shortcuts, or placeholders.

GitHub additionally retains **17 existing repository-only files**, including GitHub Actions workflows, repository community/security documents, setup utilities, and fictional examples. This status record is the remaining one file. Thus the repository has **270 tracked files** following this sync.

The four distinct master DOCX binaries were recovered from previously saved neutral template files, verified as valid Word ZIP packages, matched against the plugin's exact file sizes, and had their Git blob identifiers checked against the created GitHub objects. Master lease checks confirm 50 numbered primary clauses and seven substantive guarantee schedule headings. The 58 other reusable Word binaries were transferred from the earlier plugin export, with SHA-256 verification during staging.

## Core modules included

- Full commercial lease, rent deposit and LTA 1954 declarations drafting precedents.
- LTA 1954 contracting out (Schedule 1 notice; Schedule 2 declarations) and surrender (Schedules 3–4) workflows.
- 17 prescribed business-tenancy form *preparation worksheets*, not substitutes for official forms.
- Commercial lease renewal/termination, possession and notice-selection skills.
- Land Registry and local authority search request/review templates, priority checks and results tracking.
- Leasehold notices, consent requests and commercial contractual enforcement drafts.
- England residential notices/routing including prescribed form selection and statutory commencement checks.
- Existing conveyancing matter workbench, title, lender, company-charge, gift and completion modules.

## Important use and verification limits

This is a **source synchronization**, not confirmation that a legal notice has been served, a declaration sworn or a document executed. Prescribed-form preparation worksheets are **not legally serviceable statutory forms**. Consult the current legislation/official publisher form, actual contractual documents, rules and deadlines at each use, with supervising solicitor sign-off.

The GitHub repository is public: only neutral precedents and existing repository material were included; matter-specific client details and bank information must not be committed.

The local master DOCX integrity and structural checks passed. GitHub CI must be checked after pushing; this release record does not imply legal approval.


## 27 November 2026 scoped TA form update

The private EW Conveyancing Legal plugin has been updated to **v0.4.9**. This repository update aligns the TA6/TA7 source review, rule, catalogue and affected workflow guidance, with the same plugin version in both package manifests. The dated source-verification record is at `docs/source-verification/2026-11-27-law-society-ta-forms.md`.

This is a scoped content sync, not a fresh whole-package inventory reconciliation. Existing plugin-only and repository-only files are not all reconciled by this update. The licensed TA6 and TA7 binaries were not inspected; their catalogue flags remain unverified. No solicitor approval or issue closure is recorded.

## 29 November 2026 release

The GitHub release v0.4.10 publishes the reconciled Python and local plugin manifests, current README, TR1 panel 6 care-of address update, and the UK Finance lender requirements review dated 28 November. The private ChatGPT plugin was separately updated to v0.4.10. This scoped sync does not claim that every lender-specific instruction was verified: some Handbook content requires authorised access and current offers/case documents remain controlling. No proprietary licensed forms were inspected and no qualified solicitor approval is recorded. See `docs/source-verification/2026-11-28-uk-finance-lender-requirements.md` and `docs/source-verification/2026-11-29-tr1-and-lender-handbook.md`.

## 29 November 2026 private plugin alignment

The private EW Conveyancing Legal plugin was updated separately to **v0.4.10** after the package reconciliation. The update aligned the root and Codex plugin manifests, Python package metadata and runtime version, README/changelog, TR1 catalogue and field guide, dated TR1/UK Finance source records, and the new source-verification note. The update used an overlay and did not delete files, so existing plugin-only files and binary assets were retained. The plugin remains **private**. The GitHub release was published separately; neither distribution asserts legal approval. Point-of-use checks and human review remain necessary.

## 2 December 2026 scoped sync: 0.6.0

Main source candidate and private plugin version 0.6.0 align for the building safety specialist and the intervening 0.5.2–0.5.4 legal-pack assurance modules. Existing repository-only remortgage reconciliation, lender instructions, community and release automation are retained. The separately supplied private Together lender document, extracted text and dependent private skill/checklist are deliberately excluded from this public repository. No client records are included. The new source-watch configuration covers up to 100 monitored records, including the building safety supplements. No GitHub release tag or legal approval is implied. See CI for actual test results; check live sources at use.


## 2 December 2026 PG85 update

The PG85/PG82 electronic-signing change was merged to the repository on 2 December 2026 in PR #17. The packaged `skills/conveyancing-legal/SKILL.md` launcher now routes execution-method questions to `knowledge/practice/ELECTRONIC_SIGNING.md`. The earlier note that the private ChatGPT plugin was aligned at v0.6.0 predates this update. A GitHub merge does not synchronize the separate private plugin; its current installed contents were not available for inspection or update in this workflow. Treat private-plugin PG85 synchronization as pending. Qualified solicitor review, particularly confirmation of the provider's effective date/time capture without changing the QES document, also remains pending. Issue #16 remains open.

## 5 December 2026 release-preparation record: 0.6.3 (superseded)

The repository source was prepared for v0.6.3 at commit `2c14b23`. That preparation was superseded by the merge of the 0.6.4 registered freehold seller workflow (PR #20); no 0.6.3 tag or release was published. The runbook for that preparation was `docs/RELEASE_RUNBOOK_0.6.4.md`, now historical; the current runbook is `docs/RELEASE_RUNBOOK_0.6.10.md`. An annotated tag exists locally, but the remote tag and GitHub release were **not published** at the time of this record. Expected release assets, when published, are `conveyancing-legal-skill-v0.6.3.zip` and its `.sha256`; no checksum is published here, so read the checksum from the actual release rather than this record. The public CI run `47558852020` for that commit passed the offline verification job.

No 0.6.3 private-plugin sync has been performed or verified. The last recorded private plugin state is v0.6.0, with PG85 alignment still pending. Follow `docs/PRIVATE_PLUGIN_SYNC_CHECKLIST.md` and record the installed version after the separate update. Publication, tag creation or a private sync is not legal approval; see `docs/LEGAL_REVIEW_REGISTER.md` for outstanding review.

## 5 December 2026 CI and CodeQL record

The quality-gate batch was merged into `main` as commit `a57a78e` (after merging the v0.6.4 registered freehold seller workflow from PR #20). The new workflows ran on that commit and all passed: `Offline skill verification` completed all six jobs (`tests` on Python 3.10, 3.11 and 3.12, `quality`, `audit`, `wheel`) and CodeQL `Analyze Python` completed successfully. The existing `Public legal source watch (review queue only)` run also passed with the pinned actions. Dependabot then opened its first pip and GitHub Actions update pull requests. A successful workflow does not validate legal propositions. A v0.6.4 tag and GitHub release now exist; see the correction section at the end of this record and `docs/LEGAL_REVIEW_REGISTER.md`.

## 9 December 2026 release-preparation record: 0.6.4

`main` is at package version 0.6.4, after the merged supervised agent team, common HMLR form preparation and HMLR Word review copies. The release documents now match that tree: `docs/RELEASE_RUNBOOK_0.6.4.md` replaces the 0.6.3 runbook and records the recounted archive. A package build from `HEAD` produces **452 file entries**, **89 directory entries** and **541 `unzip -Z1` entries**; the test suite reports 348 tests, OK (skipped=6). The release-document check passes at 0.6.4 with 83 sources, 63 rules, 100 forms, 15 stages and 39 profiles. This record wrongly stated that no v0.6.4 tag or release existed; see the correction section at the end. Tagging and publishing remain separate human decisions and are not legal approval.

## 9 December 2026 source reconciliation: 0.6.7

Compared the private 0.6.6 package file by file against public main. Brought the standalone CPSE and purchaser-enquiry workflows, including the neutral worksheet, optional helper and fictional tests, into the public source without reverting newer public changes. The private Together evidence and privately supplied InterBay observations are not in the public source. A separate private overlay preserves those materials and adds the newer eligible GitHub workflow files. Source reconciliation is not a public release or a live ChatGPT runtime test.

## 18 December 2026 correction: v0.6.4 publication status

The `v0.6.4` tag and GitHub release **do exist**. Tag `v0.6.4` points at commit `abc8e524793117daeeb5780d2b6e26fe5aefaf4a` (Merge PR #20, registered freehold seller workflow). The release was published on 5 December 2026 at https://github.com/tarunag10/ew-conveyancing-legal/releases/tag/v0.6.4 with two assets: `conveyancing-legal-skill-v0.6.4.zip` and `conveyancing-legal-skill-v0.6.4.zip.sha256`. The published ZIP SHA-256 is `20571a364e3eb8498058a16ae8f28a80441075920e80bde6af139ea2ecc9048b`. A downloaded copy was rechecked on 18 December 2026: the hash matches, and the ZIP contains 354 files, 72 directories and 426 `unzip -Z1` entries, including `docs/RELEASE_RUNBOOK_0.6.3.md`. The release predates the 9 December 0.6.4 runbook and the later 0.6.5–0.6.10 source, and it remains the latest published release. `docs/RELEASE_RUNBOOK_0.6.4.md` is now a historical record; release steps for the current 0.6.10 source are in `docs/RELEASE_RUNBOOK_0.6.10.md`. A successful release or workflow is not legal approval.
