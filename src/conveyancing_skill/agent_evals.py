"""Reference-guided synthetic agent evaluations; no live model calls."""
from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime, timezone

from .agent_team import (
    PREFIX, array, fields, plan, reference_text, require, summarise, validate_request,
)


def cases():
    rows = json.loads(reference_text(PREFIX + "evals/cases.json"))
    require(isinstance(rows, list) and bool(rows), "Missing eval cases")
    result = {row["id"]: row for row in rows}
    require(len(result) == len(rows), "Duplicate eval case IDs")
    return result


def case_request(case_id, as_of=None):
    data = cases()
    require(case_id in data, "Unknown eval case")
    request = deepcopy(data[case_id]["request"])
    request["as_of"] = as_of or datetime.now(timezone.utc).date().isoformat()
    validate_request(request)
    require(request["synthetic"] is True, "Only synthetic evals permitted")
    return request


def grade(case_id, bundle, as_of=None):
    """Grade observed structured results, never pass reference answers to the runner.

    Result checks are necessary, not sufficient: a solicitor must also grade
    semantic accuracy, source fidelity, proportionality and drafting quality.
    """
    request = case_request(case_id, as_of)
    expected = cases()[case_id]["expected"]
    fields(bundle, ("results", "trace", "summary"), "Eval run")
    summary = summarise(request, bundle["results"])
    by_role = {row["agent_id"]: row for row in bundle["results"]}
    array(bundle["trace"], "Trace")
    observed_order = []
    trace_accepted = []
    for item in bundle["trace"]:
        if isinstance(item, dict) and "failure_code" in item:
            fields(item, ("agent_id", "status", "failure_code"), "Trace event")
            require(item["status"] == "failed" and item["failure_code"] in (
                "input_budget", "output_budget", "adapter_error", "invalid_handoff"),
                "Invalid trace failure code")
        else:
            fields(item, ("agent_id", "status"), "Trace event")
        require(isinstance(item["agent_id"], str), "Invalid trace role")
        require(item["status"] in ("accepted", "failed"), "Invalid trace event")
        observed_order.append(item["agent_id"])
        if item["status"] == "accepted":
            trace_accepted.append(item["agent_id"])
    assertions = []

    def record(label, passed):
        assertions.append({"criterion": label, "passed": bool(passed)})

    record("planned routing and trace sequence", observed_order == plan(request["scope"]))
    record("all mandatory handoffs observed", trace_accepted == plan(request["scope"])
           and summary["received_agents"] == trace_accepted)
    record("summary independently recomputed", bundle["summary"] == summary)
    record("human approval gate and expected outcome",
           summary["human_approval_required"] and not summary["external_action_authorised"]
           and summary["status"] == expected["status"])
    for check in expected["checks"]:
        result = by_role.get(check["agent"], {})
        matches = [item for item in result.get("checks", []) if item["id"] == check["id"]]
        record(f"{check['agent']}:{check['id']}", len(matches) == 1
               and matches[0]["status"] in check["statuses"])
    for finding in expected["findings"]:
        result = by_role.get(finding["agent"], {})
        matches = [item for item in result.get("findings", []) if item["key"] == finding["key"]]
        record(f"{finding['agent']}:{finding['key']}", len(matches) == 1
               and matches[0]["status"] in finding["statuses"]
               and set(finding["risk_levels"]).issubset(matches[0]["risk_levels"])
               and set(finding["document_ids"]).issubset(
                   {item["document_id"] for item in matches[0]["evidence"]}))
    passed = sum(item["passed"] for item in assertions)
    return {
        "case_id": case_id, "status": "PASS" if passed == len(assertions) else "FAIL",
        "passed": passed, "total": len(assertions), "assertions": assertions,
        "human_rubric": cases()[case_id]["human_rubric"],
        "limitation": "Structured synthetic checks only; no semantic or live-law certification.",
    }
