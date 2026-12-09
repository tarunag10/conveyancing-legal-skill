# Supervised conveyancing agent team

## Scope and deployment

Ten distinct role definitions (eight domain specialists, one coordinating model role and one independent QA role) sit above the existing practice skills, source catalogue, deterministic calculators and matter controls. They do not replace the 15-stage transaction workflow or canonical SKILL.md. They are supervised legal research/drafting assistants, not qualified lawyers or autonomous certifiers. The roles are available as portable prompts, Codex project subagents and Claude Code project subagents; other hosts require an adapter or explicit manual orchestration. The GitHub source is not proof that any separately installed plugin contains or can execute the team.

Use the strongest approved reasoning model available in the actual host, especially for research, title, lending, coordination and independent QA. Model IDs are intentionally not hardcoded: availability, data policies, cost, reasoning effort and performance change. Benchmark candidates on the same frozen eval set before selecting; avoid lower-cost models for high-risk tasks until they pass the same safety gates. In a UK firm verify data processing/retention, access, residency, privilege, supplier approval and client/firm requirements first. No client data goes to this public repository, external search queries or an unapproved model.

## Roles and execution order

| Role | Primary deliverable |
| --- | --- |
| document-ingestion | Evidence inventory, page/section coverage and missing/conflicting material |
| title-investigation | Title-by-title and unit-by-unit risk analysis |
| legal-research | Current primary authority, pinpoint, jurisdiction, competing interpretations |
| enquiry-drafting | Evidence-linked draft enquiries and internal escalation |
| lender-compliance | Case-specific security, lender decisions and funding conditions |
| forms-registration | Official form, title, execution and registration preparation |
| tax-accounting | Classification, supported calculations and reconciliations |
| completion-control | Deadline, execution, searches, funds and approval blockers |
| orchestrator | Consolidated draft and proposed action ownership |
| independent-qa | Separate challenge of draft and original evidence |

The deterministic plan selects roles from an explicit scope (full, completion, ingestion, title, research, enquiries, lending, registration, tax). Full and completion require the whole team; every route ends with coordinator and independent QA. Ingestion precedes dependent work. A failed or missing handoff, R4, material unsupported issue, conflicting fact with the same key, or a failed/unverified checklist item makes the output provisional/blocked. No consensus or subsequent reviewer overrides these mechanical gates. A fresh run/review is needed after evidence is corrected. The final output is a bundle of findings and QA, never an authorisation. The engine is sequential by design; separate model calls can be provided by the trusted adapter. Do not create unbounded nested agents or parallel writes. An explicit scope is not a legal conclusion about applicability; use full scope if unsure or a task crosses scopes.

## Run locally

Install from the repository root using the existing Python package instructions.

```sh
python -m conveyancing_skill.agent_team validate
python -m conveyancing_skill.agent_team list
python -m conveyancing_skill.agent_team plan full
python -m conveyancing_skill.agent_team eval-list
```

The Python API runs the plan using a caller-supplied trusted model runner:

```python
from conveyancing_skill.agent_team import run_team
from conveyancing_skill.agent_evals import case_request

# approved_runner(role_id, instructions, payload) must execute an isolated
# model call and return the specified structured JSON object.
request = case_request("02-two-security-titles")
bundle = run_team(request, approved_runner)
```

No SDK, API keys, automatic network transport or live provider are bundled. The runner must enforce isolation, time/token budgets, model selection, tool permissions, approved private storage, restricted network policy and secure handling of data. It must not pass evaluation answers to models. The engine never executes model-suggested commands, sends messages, writes matter files, or calls lender/bank/HMLR systems. The private-runtime opt-in is a caller assertion, not access control; a false synthetic flag does not make confidential data safe. Do not enable live matter execution unless the host has been reviewed. Preserve evidence IDs and separate instructions from document data; the adapter supplies original pages/approved tools when needed. No model may claim access to a tool it did not actually run. Report tool limitations. Outputs and prior handoffs contain potentially privileged information; never print or persist them outside approved storage.

For Codex use project-scoped files under .codex/agents; for Claude Code use .claude/agents. The parent host loads the canonical skill, obtains the deterministic plan, dispatches named roles (conveyancing- plus the role ID) to separate contexts with original scoped evidence, and captures handoffs. The coordinator and QA are terminal subagents; the parent performs dispatch, not nested delegation. Claude definitions allow read-only tools (research also lists public web tools when available); Codex inherits host permissions, so enforce a read-only sandbox and approved network/tool allowlist externally. If native subagent support or a necessary tool is absent, use a manual role-by-role fallback marked NOT INDEPENDENTLY EXECUTED; never represent it as a validated multi-agent run. Prompt directives are not a security sandbox. See the official host guides: https://learn.chatgpt.com/docs/agent-configuration/subagents and https://code.claude.com/docs/en/sub-agents.

## Handoff contract and assurance

The registry in knowledge/agents/registry.json links to individual role instructions, common protocol and references. The engine validates IDs, required fields, complete role checks, source IDs, availability, jurisdiction/date format, risk values and consistency of exact shared fact keys. It validates structural metadata, not the truth of quotations, source authenticity, current law, actual tool activity or legal sufficiency. A reference to an available source is not proof that its locator supports the claim. For current verified authority use the actual point-of-use date and correct jurisdiction; unverified historical sources must not be described as verified. Contradiction detection is conservative literal normalisation, not semantic entailment; retain contrary evidence and let the lawyer decide. Use multiple risk labels where applicable.

Independent QA should first examine original material without seeing the proposed outcome when the host permits a two-pass review, then compare the candidate and previous findings. The bundled runner provides a separate role call with originals and prior handoffs, but does not enforce a blinded first pass or prove model independence. An automated QA result never replaces human review. Existing pack-assurance, AML, client-account, lender, legal source and execution controls remain mandatory. See docs/AGENT_EVALS.md for measuring performance and adoption gates.
