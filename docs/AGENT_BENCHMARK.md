# Conveyancing agent benchmark kit

The kit runs the existing 44 fictional cases through the existing handoff validator and grader. It accepts no matter files. The default execution uses an answer-independent test double with no network access. Live mode is tool-free and uses the selected model for every call in both configurations.

## Reproduce the offline demonstration

Python 3.10 or later is sufficient. From the project root:

```sh
PYTHONPATH=src python -m conveyancing_skill.agent_benchmark \
  --as-of 2026-12-09 --repeats 3 --rates 1 0.1 1.25 4 \
  --output ../conveyancing-benchmark-mock
PYTHONPATH=src python -m unittest discover -s tests -p 'test_agent_benchmark.py' -v
```

The example rates are arbitrary inputs for testing cost arithmetic. The 100 input and 20 output tokens reported by each mock call are fixed fixture values. The output directory must be new and outside the checkout. Add `--case 02-two-security-titles` for a targeted lending run or repeat `--case` to select several cases. Use the same evidence date, model version, selection and generation limits across comparisons.

## Provider compatibility

API request and response contracts were checked against public documentation on 9 December 2026 and exercised with local HTTP response fixtures. Endpoint acceptance, actual model availability for your account, pricing and model performance require an approved live run. The adapter has no SDK dependency.

| Provider | Example model ID | Contract and documentation |
| --- | --- | --- |
| OpenAI | `gpt-5.4-mini-2026-03-17` | Responses API, strict `text.format` JSON Schema, `store: false`. [Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses) · [Model](https://developers.openai.com/api/docs/models/gpt-5.4-mini) |
| Anthropic | `claude-sonnet-4-6` | Messages API, `anthropic-version: 2023-06-01`, `output_config.format`. [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) · [Models](https://platform.claude.com/docs/en/models/overview) |
| Gemini Developer API | `gemini-3.6-flash` | `v1beta:generateContent`, `responseMimeType` and `responseJsonSchema` in `generationConfig`. [API reference](https://aistudio.google.com/api-reference/generate-content) · [Model](https://aistudio.google.com/docs/models/gemini-3.6-flash) |

Following separate approval for paid calls, configure the provider key in the process environment using `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or `GEMINI_API_KEY`. Keep values out of command arguments. For example, case 02 requires eight requests per paired trial, so a one-repeat contract smoke test would be:

```sh
PYTHONPATH=src python -m conveyancing_skill.agent_benchmark \
  --provider openai --model gpt-5.4-mini-2026-03-17 \
  --case 02-two-security-titles --repeats 1 \
  --approve-live --max-calls 8 --output ../conveyancing-openai-smoke
```

The full 44-case, three-repeat comparison allows up to 1,029 requests per provider. The request ceiling and per-call output limit bound call count and generation. They do not cap billed spend. The socket timeout is configurable and the harness makes no automatic retries. Confirm model context capacity for the largest role or the single-agent reference bundle, output capacity, and account-specific rates before an approved run. Provider-default sampling and reasoning settings apply. The CLI seed controls run order only.

Price inputs are USD per million tokens in the order uncached input, cached input, cache writes and output. OpenAI cached input is deducted from total input before applying the uncached rate. Anthropic reports cache read and write separately. Gemini thinking tokens are included in output and its cached tokens are deducted from prompt tokens. Use rates for the actual model, tier and context length. A single rate per bucket is an estimate and cannot capture tier changes within a run, storage fees, credits or tax. Requests without usage are visibly unpriced. Failed calls can still incur charges.

## Experimental design

- **Single** uses one fresh context and a deduplicated union of the planned role references. It authors all role-labelled handoffs in one response, including a QA self-check. The existing team engine validates them in planned order. Its trace describes handoff processing, with actual model calls recorded separately.
- **Supervised** uses the existing team engine with a fresh provider request per role. Later roles receive accepted prior handoffs and failure IDs through the normal synthetic workflow. The coordinating and QA roles get distinct calls. QA uses the same model and can see prior outputs.
- Both use the same evidence, role prompts and grading criteria. The workflow comparison includes differences in context, access to prior outputs, and the number of calls. The output cap is per call, so this comparison does not hold aggregate tokens or cost fixed.
- Candidate inputs use opaque matter IDs. The benchmark coverage column is removed from the general checklist before transmission. Reference expectations and reviewer rubrics stay in the local scoring path. Provider requests have no filesystem access, search tools or conversation IDs. Because the cases are public, prior model exposure remains possible. Use solicitor-authored holdouts for claims about generalisation.
- Provider schemas enforce a common structural subset. The existing Python validator enforces exact keys, role checks, risk labels, request identity, quote anchoring and the other handoff rules. Unsupported outputs and failed calls stay visible in the trace. Exact quotations can still be irrelevant or misinterpreted. Current-law verification is outside this tool-free experiment.

## Read and present the results

| Output | Purpose |
| --- | --- |
| `manifest.json` | Version, corpus fingerprint, settings, rates, planned call ceiling and evidence date |
| `trials.jsonl` | One row per case, repeat and configuration. Includes grader assertions, critical flags, required document and quote coverage, accepted handoffs, trace, call latency, usage and estimate where available. Each submitted prompt and schema has a hash. Rows are flushed as runs finish. |
| `review.jsonl` | Review packets with opaque IDs, original synthetic evidence and candidate handoffs. Share this with the reviewer before revealing model, configuration, grader results or reference rubric. |
| `report.md` | Side-by-side operating metrics and paired grader outcomes. A report is written after the scheduled trials finish. |

A missed R4 assertion is an automated critical flag even when another check blocks the matter. An adverse case reaching draft review also flags a false-negative blocker. A complete positive control sent to blocked/provisional counts as a false-positive blocker. Incomplete positive controls are reported separately. Required document coverage measures reference recall and quote anchoring measures structural fidelity. Use the [independent solicitor scorecard](../templates/AGENT_BENCHMARK_SOLICITOR_REVIEW.md) to assess what the model actually inferred from the evidence, including false facts, material omissions and unnecessary blockers on adverse cases.

For a portfolio demonstration, use the report, a fictional case walkthrough and the solicitor scorecard. In case 02, ask the reviewer to locate both intended titles in the source evidence, identify the omitted title in the draft charge, verify the model linked the two documents, and check that the proposed next step keeps funding and completion subject to solicitor review. A blanket block can fail the case because it never found the missing title. Keep mock and live results labelled and mark the solicitor-review status.
