"""Model-neutral, supervised conveyancing agent handoffs.

No model/network calls, external actions, or persistent matter storage are
implemented here. A trusted host supplies a runner for each isolated role.
"""
from __future__ import annotations

import argparse
import json
import re
from copy import deepcopy
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from .engine import ROOT, LegalReviewRequired

PREFIX = "knowledge/agents/"
SPECIALISTS = (
    "document-ingestion", "title-investigation", "legal-research",
    "enquiry-drafting", "lender-compliance", "forms-registration",
    "tax-accounting", "completion-control",
)
TAIL = ("orchestrator", "independent-qa")
ROLES = SPECIALISTS + TAIL
SCOPES = {
    "full": SPECIALISTS,
    "completion": SPECIALISTS,
    "ingestion": ("document-ingestion",),
    "title": ("document-ingestion", "title-investigation", "legal-research"),
    "research": ("document-ingestion", "legal-research"),
    "enquiries": ("document-ingestion", "title-investigation", "legal-research",
                  "enquiry-drafting", "lender-compliance"),
    "lending": ("document-ingestion", "title-investigation", "legal-research",
                "lender-compliance", "forms-registration"),
    "registration": ("document-ingestion", "title-investigation", "legal-research",
                     "lender-compliance", "forms-registration"),
    "tax": ("document-ingestion", "legal-research", "tax-accounting"),
}
RISKS = {"R0", "R1", "R2", "R3", "R4"}
FINDING_STATES = {"evidenced", "asserted", "missing", "unverified", "conflicting"}
CHECK_STATES = {"pass", "fail", "unverified", "not-applicable"}
KEY = re.compile(r"[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)*\Z")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")


def require(condition, message):
    if not condition:
        raise LegalReviewRequired(message)


def fields(value, required, label):
    require(isinstance(value, dict) and set(value) == set(required),
            f"{label}: unexpected or missing fields")


def nonblank(value, label):
    require(isinstance(value, str) and bool(value.strip()), f"{label}: required text")


def array(value, label):
    require(isinstance(value, list), f"{label}: expected array")


def allowed(value, choices, label):
    require(isinstance(value, str) and value in choices, f"{label}: invalid choice")


def identifier(value, pattern, label):
    require(isinstance(value, str) and bool(pattern.fullmatch(value)),
            f"{label}: invalid identifier")


def iso_day(value, label):
    require(isinstance(value, str), f"{label}: expected ISO date")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise LegalReviewRequired(f"{label}: invalid ISO date") from exc
    require(parsed.isoformat() == value, f"{label}: expected YYYY-MM-DD")
    return parsed


def reference_text(relative):
    path = (ROOT / relative).resolve()
    require(ROOT in path.parents and path.is_file(), "Missing agent reference")
    return path.read_text(encoding="utf-8")


def registry():
    data = json.loads(reference_text(PREFIX + "registry.json"))
    require(data.get("version") == 1, "Unsupported agent registry version")
    rows = data["roles"]
    require(tuple(row["id"] for row in rows) == ROLES, "Agent registry order or IDs changed")
    for row in rows:
        require(bool(row["checks"]) and len(set(row["checks"])) == len(row["checks"]),
                "Duplicate or absent agent check IDs")
        for check in row["checks"]:
            identifier(check, KEY, "Check ID")
        reference_text(row["prompt"])
        for ref in row["references"]:
            reference_text(ref)
    return {row["id"]: row for row in rows}


def plan(scope):
    allowed(scope, SCOPES, "Scope")
    return list(SCOPES[scope] + TAIL)


def validate_request(request):
    fields(request, ("matter_id", "jurisdiction", "as_of", "scope", "synthetic",
                     "task", "documents"), "Request")
    identifier(request["matter_id"], ID, "Matter ID")
    allowed(request["jurisdiction"], {"england", "wales"}, "Jurisdiction")
    iso_day(request["as_of"], "As of")
    plan(request["scope"])
    require(type(request["synthetic"]) is bool, "Synthetic flag must be boolean")
    nonblank(request["task"], "Task")
    array(request["documents"], "Documents")
    seen = set()
    for doc in request["documents"]:
        fields(doc, ("document_id", "state", "text"), "Document")
        identifier(doc["document_id"], ID, "Document ID")
        require(doc["document_id"] not in seen, "Duplicate document ID")
        seen.add(doc["document_id"])
        allowed(doc["state"], {"available", "partial", "unreadable"}, "Document state")
        require(isinstance(doc["text"], str), "Document text must be a string")
        if doc["state"] == "available":
            nonblank(doc["text"], "Available document")
    return request


def validate_evidence(evidence, request):
    array(evidence, "Evidence")
    docs = {doc["document_id"]: doc for doc in request["documents"]}
    for item in evidence:
        fields(item, ("document_id", "locator"), "Evidence reference")
        identifier(item["document_id"], ID, "Evidence document ID")
        require(item["document_id"] in docs, "Evidence references an unknown document")
        nonblank(item["locator"], "Evidence locator")
    return bool(evidence) and all(docs[item["document_id"]]["state"] == "available" for item in evidence)


def validate_authorities(authorities, request):
    array(authorities, "Authorities")
    current = False
    for item in authorities:
        fields(item, ("url", "pinpoint", "jurisdiction", "checked_on", "status"), "Authority")
        nonblank(item["url"], "Authority URL")
        try:
            uri = urlsplit(item["url"])
            valid = (uri.scheme == "https" and bool(uri.hostname)
                     and uri.username is None and uri.password is None
                     and not any(ch.isspace() for ch in item["url"]))
        except ValueError:
            valid = False
        require(valid, "Authority must be an HTTPS URL without credentials")
        nonblank(item["pinpoint"], "Authority pinpoint")
        allowed(item["jurisdiction"], {"england", "wales", "england-and-wales"},
                "Authority jurisdiction")
        allowed(item["status"], {"verified", "unverified"}, "Authority status")
        if item["checked_on"] is not None:
            checked = iso_day(item["checked_on"], "Authority checked date")
            require(checked <= iso_day(request["as_of"], "As of"), "Future authority check")
        if item["status"] == "verified":
            require(item["checked_on"] == request["as_of"], "Authority not checked on as-of date")
            require(item["jurisdiction"] in {request["jurisdiction"], "england-and-wales"},
                    "Verified authority jurisdiction mismatch")
            current = True
    return current


def validate_handoff(result, role, request, definitions=None):
    validate_request(request)
    definitions = definitions if definitions is not None else registry()
    allowed(role, definitions, "Agent ID")
    fields(result, ("agent_id", "matter_id", "state", "findings", "checks", "actions"),
           "Handoff")
    require(result["agent_id"] == role, "Wrong agent ID")
    require(result["matter_id"] == request["matter_id"], "Wrong matter ID")
    allowed(result["state"], {"draft", "partial", "blocked"}, "Handoff state")
    for prop in ("findings", "checks", "actions"):
        array(result[prop], prop)
    keys = set()
    for item in result["findings"]:
        fields(item, ("key", "kind", "status", "value", "risk_levels", "evidence",
                      "authorities"), "Finding")
        identifier(item["key"], KEY, "Finding key")
        require(item["key"] not in keys, "Duplicate finding key")
        keys.add(item["key"])
        allowed(item["kind"], {"fact", "legal", "issue", "recommendation"}, "Finding kind")
        allowed(item["status"], FINDING_STATES, "Finding status")
        nonblank(item["value"], "Finding value")
        array(item["risk_levels"], "Risk levels")
        for risk in item["risk_levels"]:
            allowed(risk, RISKS, "Risk")
        require(len(set(item["risk_levels"])) == len(item["risk_levels"]), "Duplicate risk")
        primary = validate_evidence(item["evidence"], request)
        current = validate_authorities(item["authorities"], request)
        if item["status"] == "evidenced":
            pure_research = (request["scope"] == "research" and not request["documents"]
                             and item["kind"] == "legal" and current)
            require(primary or pure_research, "Evidenced finding requires available document evidence")
            if item["kind"] == "legal":
                require(current, "Evidenced legal finding requires current authority")
    expected = set(definitions[role]["checks"])
    actual = set()
    for item in result["checks"]:
        fields(item, ("id", "status", "basis", "evidence", "authorities"), "Check")
        identifier(item["id"], KEY, "Check ID")
        require(item["id"] in expected and item["id"] not in actual,
                "Unknown or duplicate role check")
        actual.add(item["id"])
        allowed(item["status"], CHECK_STATES, "Check status")
        nonblank(item["basis"], "Check basis")
        primary = validate_evidence(item["evidence"], request)
        current = validate_authorities(item["authorities"], request)
        if item["status"] == "pass":
            process_check = (role == "orchestrator" or (role == "independent-qa" and
                             item["id"] in {"coverage", "contradictions", "unsafe_claims", "human_gate"}))
            require(primary or current or process_check,
                    "Passing substantive check requires evidence or current authority")
        mandatory = {"orchestrator": set(definitions["orchestrator"]["checks"]),
                     "independent-qa": {"coverage", "contradictions", "unsafe_claims", "human_gate"}}
        require(item["status"] != "not-applicable" or item["id"] not in mandatory.get(role, set()),
                "Mandatory coordination or assurance check cannot be inapplicable")
    require(actual == expected, "Required role checks omitted")
    if result["state"] == "draft":
        require(bool(result["findings"]), "Draft must contain at least one finding")
        require(any(item["status"] == "pass" for item in result["checks"]),
                "Draft cannot consist solely of unresolved or inapplicable checks")
    action_keys = set()
    for item in result["actions"]:
        fields(item, ("key", "action", "owner", "deadline"), "Action")
        identifier(item["key"], KEY, "Action key")
        require(item["key"] not in action_keys, "Duplicate action key")
        action_keys.add(item["key"])
        nonblank(item["action"], "Action")
        if item["owner"] is not None:
            nonblank(item["owner"], "Action owner")
        if item["deadline"] is not None:
            iso_day(item["deadline"], "Action deadline")
    return result


def summarise(request, results):
    """Recompute mechanical gates; do not trust model-reported readiness."""
    validate_request(request)
    definitions = registry()
    array(results, "Results")
    order = plan(request["scope"])
    seen, blockers, facts = [], [], {}
    for result in results:
        require(isinstance(result, dict), "Result must be an object")
        role = result.get("agent_id")
        allowed(role, order, "Planned agent")
        require(role not in seen, "Duplicate agent handoff")
        require(not seen or order.index(role) > order.index(seen[-1]), "Out-of-order handoff")
        validate_handoff(result, role, request, definitions)
        seen.append(role)
        if result["state"] != "draft":
            blockers.append(f"{role}: {result['state']} handoff")
        for check in result["checks"]:
            if check["status"] in {"fail", "unverified"}:
                blockers.append(f"{role}: {check['id']} {check['status']}")
        for item in result["findings"]:
            if "R4" in item["risk_levels"] or item["status"] == "conflicting":
                blockers.append(f"{role}: {item['key']} unresolved")
            if item["status"] in {"missing", "unverified", "asserted"} and (
                set(item["risk_levels"]) & {"R2", "R3", "R4"} or item["kind"] == "legal"
            ):
                blockers.append(f"{role}: {item['key']} not established")
            if item["kind"] == "fact" and item["status"] == "evidenced":
                norm = " ".join(item["value"].split()).casefold()
                facts.setdefault(item["key"], set()).add(norm)
    missing = [role for role in order if role not in seen]
    blockers.extend(f"{role}: missing handoff" for role in missing)
    conflicts = sorted(key for key, values in facts.items() if len(values) > 1)
    blockers.extend(f"{key}: conflicting evidenced facts" for key in conflicts)
    return {
        "status": "BLOCKED_OR_PROVISIONAL" if blockers else "DRAFT_FOR_SOLICITOR_REVIEW",
        "planned_agents": order, "received_agents": seen, "missing_agents": missing,
        "conflicting_keys": conflicts, "blockers": sorted(set(blockers)),
        "human_approval_required": True, "external_action_authorised": False,
        "limitation": "Structural evidence and consistency checks only; not legal verification.",
    }


def instructions_for(role, definitions):
    definition = definitions[role]
    paths = ["core/OPERATING_STANDARD.md", "core/EVIDENCE_AND_RISK.md",
             "core/SOURCE_POLICY.md", PREFIX + "PROTOCOL.md", PREFIX + "ISSUE_KEYS.md", definition["prompt"]]
    paths.extend(ref for ref in definition["references"] if ref not in paths)
    return "\n\n".join(f"Reference: {path}\n{reference_text(path)}" for path in paths)


def run_team(request, runner, *, approved_private_runtime=False):
    """Call a trusted host adapter as runner(role_id, instructions, payload).

    The adapter must isolate each model invocation, enforce permissions and data
    controls, and return the JSON object. No retries, recursive delegation or
    external actions are implemented. Exceptions are redacted in the trace.
    """
    validate_request(request)
    require(callable(runner), "A trusted model runner is required")
    require(request["synthetic"] or approved_private_runtime is True,
            "Live matter requires an explicitly approved private runtime")
    definitions = registry()
    results, trace = [], []
    for role in plan(request["scope"]):
        payload = {"request": deepcopy(request), "prior_handoffs": deepcopy(results),
                   "prior_failed_agents": [item["agent_id"] for item in trace
                                           if item["status"] == "failed"]}
        try:
            result = runner(role, instructions_for(role, definitions), payload)
            validate_handoff(result, role, request, definitions)
            results.append(deepcopy(result))
            trace.append({"agent_id": role, "status": "accepted"})
        except Exception:
            # Adapter errors may contain privileged text, credentials or file paths.
            # Do not propagate or retain them; an absent handoff is a hard gate.
            trace.append({"agent_id": role, "status": "failed"})
    return {"results": results, "trace": trace, "summary": summarise(request, results)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    p = sub.add_parser("plan")
    p.add_argument("scope", choices=sorted(SCOPES))
    sub.add_parser("validate")
    sub.add_parser("eval-list")
    p = sub.add_parser("eval-case")
    p.add_argument("case_id")
    p.add_argument("--as-of")
    p = sub.add_parser("grade")
    p.add_argument("case_id")
    p.add_argument("results", type=Path)
    p.add_argument("--as-of")
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            result = list(registry().values())
        elif args.command == "plan":
            result = {"scope": args.scope, "agents": plan(args.scope)}
        elif args.command == "validate":
            result = {"status": "PASS", "agents": len(registry()), "scopes": len(SCOPES)}
        else:
            from .agent_evals import cases, case_request, grade
            if args.command == "eval-list":
                result = [{"id": item["id"], "description": item["description"]}
                          for item in cases().values()]
            elif args.command == "eval-case":
                result = case_request(args.case_id, args.as_of)
            else:
                # The CLI is for public synthetic evals only, never live matter logs.
                bundle = json.loads(args.results.read_text(encoding="utf-8"))
                result = grade(args.case_id, bundle, args.as_of)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1 if args.command == "grade" and result["status"] != "PASS" else 0
    except (LegalReviewRequired, OSError, ValueError):
        # Do not print possibly confidential input or exception details.
        parser.exit(2, "Agent team: invalid input or unavailable reference; inspect privately.\n")


if __name__ == "__main__":
    raise SystemExit(main())
