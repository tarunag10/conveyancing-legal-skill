# LeanConvey: formal verification and continuous legal knowledge engineering
Status: experimental foundation, not a production verification service. Baseline: Conveyancing Legal Skill 0.6.9; separate LeanConvey 0.1.0. Preserve existing plugin, licences, Python interfaces, release channels and current legal rules. No confidential matter data.

## Objectives and non-goals
Develop a parallel formal layer in the same repository. The main plugin remains authoritative for natural language, research, document extraction, enquiries, drafting and specialist workflows. Lean verifies specified predicates and proofs on typed assumptions. Do not replace solicitor judgment, authenticate documents, guarantee completeness of legal research, certify completion, release money, or claim mathematical correctness of law itself.

## Architecture
- Canonical inputs: knowledge/legislation/rules.json, source-index.json, tax-rates.json, practice modules, workflows, lenders, core policies, existing schemas and synthetic agent evaluations. The repository's documented inventory counts are not coverage measurements; compute live counts.
- formal/: isolated Lake project, pinned toolchain, typed evidence, safety predicates, proofs, regression examples and executable. Standard plugin never imports it.
- formal-bridge/: JSON schema, candidate mapping, deterministic inventory, independent Python reference predicate and opt-in runtime adapter. Inputs carry explicit status: confirmed, missing, unknown, contradictory. Future evidence schema adds document ID, page, legal source ID, version, effective period, review provenance and applicable jurisdiction.
- CI: separate build and sync workflow; main plugin tests remain unchanged. No auto-merging generated legal rules. No external model provider by default.
- Runtime outputs: model agreement, mismatch, unavailable, runtime error or invalid input. Human review always mandatory. A verified theorem and a case outcome are distinct; never label a case legally verified based on agreement.
- Deployment: standard (default unchanged), assisted verification (opt-in), independent shadow evaluation (compare outcomes), strict assurance (future: fail closed for a formal assurance claim only; never bypass existing legal approval). Private ChatGPT deployment separately versioned; a local Lean runtime or approved MCP/service required.

## Continuous development lifecycle
1. Main plugin updates legal source records or knowledge normally.
2. Push/PR triggers inventory and build. Rule IDs and exact rule and linked authority record comparison classify new, removed and stale candidates; manifest captures broader knowledge hashes. CI publishes a review artifact with changed knowledge paths against the event base commit when available. Drift does not block ordinary plugin development; strict CLI checking is available. A source-watch event is a review item, not automatic law.
3. Generate a structured review queue; prioritise high-risk changed requirements. Future deterministic translator supports only typed expressions, never arbitrary prose. Optional AI agent drafts candidates in isolation using source snippets, typed schema and adversarial tests; no credentials, private documents or unchecked execution.
4. Compile proofs using pinned Lean; reject unfinished proofs or unapproved axioms. Independent reviewers assess statement strength and vacuity, counterexamples, exception coverage, source fidelity and relevant dates. Run paired Python/Lean cases and existing tests.
5. Maintain candidate PRs separate from source updates. A qualified legal reviewer approves interpretation and scope; technical reviewer approves proof and runtime implementation. Record source hash, revision, toolchain, theorem name, reviewer, effective date and proof assumptions. A stale, removed, unreviewed or unsupported formalisation cannot support a legal assurance claim.
6. Publish coverage and unresolved gaps. Re-run on rule, source, model, toolchain and input schema changes. Future integrations read signed/versioned proof manifests. Never sync private plugin automatically from a GitHub merge.

## Phased roadmap and acceptance criteria
| Phase | Deliverable | Acceptance |
|---|---|---|
| 0 | Isolated branch, plan and licence register | Existing plugin files unchanged |
| 1 | Lake project, evidence states, safety theorems, deadline arithmetic, bridge | Lean build, examples and bridge tests pass; no approval result |
| 2 | Full rule coverage inventory and reviewed mapping schema | Every source ID accounted for; drift detected; legal review state explicit |
| 3 | Structured rule DSL, deterministic generator, source and version metadata | Reproducible generation; schema validation; unsupported constructs rejected |
| 4 | Formalise scoped multi-title, evidence gates, registration and deadlines | Missing/unknown/conflict tests; independent legal review; no holiday substitution |
| 5 | Extend to OS1/OS2 working days, SDLT/LTT scoped arithmetic, Companies House charges, TR1/AP1, execution routes | Current official sources, effective dates and exceptions; independently calculated test oracles |
| 6 | Integrate synthetic agent benchmark and independent Python/Lean comparison | Reuse cases by semantics not expected answers; positive controls, mutation tests, holdout cases |
| 7 | AI-assisted candidate generation | Restricted execution, source citations, no unapproved axioms or auto-approval; reviewer-controlled PR |
| 8 | Optional local CLI/agent integration | Standard mode unchanged; timeout/missing-runtime/mismatch tested; no unsafe fallbacks |
| 9 | Optional approved MCP/service for ChatGPT | Authentication, tenant isolation, confidentiality, minimal data, signed provenance and separately verified plugin install |
| 10 | Release and ongoing maintenance | Versioned artefacts, reproducible builds, coverage report, rollback and review schedule |

## Priority backlog
P0: missing security titles, contradictions, mandatory lender conditions, incomplete evidence, human sign-off invariants. P1: date arithmetic and working-day schedules with explicitly verified calendars; statutory trigger and exception review; separate England/Wales and lender products. P2: execution and electronic route distinctions (PG8/82/85), registration title mapping, charge discharge and conditional undertakings. P3: SDLT/LTT band calculations for narrowly defined cases with no inferred reliefs. P4: building safety, leasehold and auction rules with applicability exceptions. Discretionary matters (marketability, fraud, contract construction) require escalation rather than formal approval.

## Test strategy
Compile-time universal proofs plus examples; test every evidence state, omitted and duplicate titles, positive controls, timeouts, nonzero exits, output mismatch; exhaustive small-state enumeration where feasible. Later mutate rules, source versions and input facts; verify rejected unsafe states, record false positives and false negatives separately. Run existing Python CI and benchmark independently; never equate synthetic replay with actual model capability. Use actual independently reviewed legal fixtures, not confidential data.

## Metrics
Rule inventory coverage, candidate coverage, compiled proof coverage, independently legally reviewed coverage (different denominators), stale/removed rules, unresolved exceptions, build status, false-negative blocker count, false-positive blocker count, Python/Lean disagreement, reproducibility, review provenance. Initial legal-review coverage is zero. Never use number of lines or theorems as a quality proxy.

## Release and rollback
Separate version for formal project. Default plugin behaviour and release manifests untouched in foundation. Build with pinned toolchain and CI action; publish formal artefacts only after passing checks and approvals. Roll back by disabling optional interface or reverting its own PR; no migration of existing matters required. Future private plugin changes follow docs/PRIVATE_PLUGIN_SYNC_CHECKLIST.md. Record blockers and test evidence honestly.

## References
Lean: https://github.com/leanprover/lean4 ; Lake: https://lean-lang.org/ ; Lean action: https://github.com/leanprover/lean-action ; Mathlib: https://github.com/leanprover-community/mathlib4 ; Leanvidhan: https://github.com/Kuberwastaken/leanvidhan ; LegalLean: https://legal-lean.aguilar-pelaez.co.uk/ ; Catala: https://catala-lang.org/ ; Z3: https://github.com/Z3Prover/z3 . Study as references; no third-party code vendored at this stage. Check exact licence and notices before any incorporation.

## Foundation inventory refinement
Include both primary and building-safety supplemental rules and authorities. Persist a technical knowledge snapshot and compare all tracked knowledge paths to it; classify new unmapped IDs independently of legacy gaps. Report baseline drift and event-specific changed paths; explicit strict CLI detects drift while ordinary plugin updates remain nonblocking. Neither baseline nor candidate mapping is legal approval.
