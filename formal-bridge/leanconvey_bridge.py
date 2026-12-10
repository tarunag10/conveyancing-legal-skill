"""Experimental, opt-in bridge. No network, no client identifiers in output, no approval."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
BINARY = ROOT / "formal/.lake/build/bin/leanconvey"
STATUSES = {"confirmed", "missing", "unknown", "contradictory"}
GATES = ("priority", "insurance", "redemption", "lender_conditions")
EXPECTED = {"schema_version", "required_titles", "title_evidence", *GATES}


def unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)


def digest(record: Any) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def index_records(records: Any, key: str) -> dict[str, dict]:
    if not isinstance(records, list):
        raise ValueError("record list required")
    result = {}
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get(key), str) or not record[key]:
            raise ValueError("invalid record identifier")
        if record[key] in result:
            raise ValueError("duplicate record identifier")
        result[record[key]] = record
    return result


def inventory(root: Path = ROOT, mapping_path: Path = HERE / "rule-mapping.json") -> dict[str, Any]:
    rules = read_json(root / "knowledge/legislation/rules.json")
    sources = index_records(read_json(root / "knowledge/legislation/source-index.json"), "id")
    mappings = read_json(mapping_path)["mappings"]
    by_id = index_records(rules, "id")
    by_mapping = index_records(mappings, "rule_id")
    for rule_id, mapping in by_mapping.items():
        baseline = mapping.get("baseline")
        source_baseline = mapping.get("source_baseline")
        if (not isinstance(baseline, dict) or baseline.get("id") != rule_id
                or not isinstance(source_baseline, dict)
                or not isinstance(baseline.get("source_id"), str)
                or source_baseline.get("id") != baseline["source_id"]):
            raise ValueError("invalid mapping baseline")
    entries = []
    for rule_id in sorted(by_id.keys() | by_mapping.keys()):
        record = by_id.get(rule_id)
        mapping = by_mapping.get(rule_id)
        source_id = record.get("source_id") if record else None
        source = sources.get(source_id) if isinstance(source_id, str) else None
        if record is None:
            state = "removed_source_rule"
        elif mapping is None:
            state = "not_formalised"
        elif mapping.get("baseline") != record or source is None or mapping.get("source_baseline") != source:
            state = "stale_candidate"
        else:
            state = "candidate_not_legally_reviewed"
        entries.append({"rule_id": rule_id, "status": state,
                        "rule_sha256": digest(record) if record is not None else None,
                        "source_id": source_id,
                        "source_sha256": digest(source) if source is not None else None,
                        "scope": mapping.get("scope") if mapping else None})
    counts = {s: sum(e["status"] == s for e in entries)
              for s in sorted({e["status"] for e in entries})}
    # Hash every tracked-style knowledge input; content is not emitted.
    manifest = {}
    for folder in ("knowledge", "core"):
        for p in sorted((root / folder).rglob("*")):
            if p.is_file() and not p.is_symlink():
                manifest[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    for name in ("SKILL.md",):
        p = root / name
        if p.is_file() and not p.is_symlink():
            manifest[name] = hashlib.sha256(p.read_bytes()).hexdigest()
    return {"schema_version": 1, "source_rule_count": len(rules), "counts": counts,
            "entries": entries, "knowledge_manifest": manifest,
            "legal_review_required": True, "legally_verified_count": 0}


def validate(data: Any) -> list[str]:
    if not isinstance(data, dict) or set(data) != EXPECTED or type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("invalid input schema")
    titles, evidence = data["required_titles"], data["title_evidence"]
    if (not isinstance(titles, list) or not 1 <= len(titles) <= 100
            or any(not isinstance(t, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,64}", t) is None for t in titles)
            or len(set(titles)) != len(titles)):
        raise ValueError("required titles must be unique nonempty synthetic identifiers")
    if not isinstance(evidence, dict) or set(evidence) != set(titles):
        raise ValueError("title evidence must exactly match required titles")
    states = [data[k] for k in GATES] + [evidence[t] for t in titles]
    if any(not isinstance(s, str) or s not in STATUSES for s in states):
        raise ValueError("invalid evidence status")
    return states


def verify(data: Any) -> dict[str, Any]:
    states = validate(data)
    expected = "conditions_satisfied" if all(s == "confirmed" for s in states) else "blocked"
    result = {"schema_version": 1, "scope": "modelled safety conditions only",
              "python_outcome": expected, "lean_outcome": None, "status": "unavailable",
              "human_review_required": True, "completion_authorised": False,
              "legal_interpretation_verified": False}
    try:
        # Executable is fixed to the trusted local build, never supplied by
        # request data or command-line flags. All arguments are enumerated
        # statuses; no shell or untrusted executable selection is involved.
        if BINARY.resolve() != BINARY:
            return result
        process = subprocess.run([str(BINARY), "check", *states], capture_output=True,
                                 encoding="utf-8", timeout=15, check=False, shell=False)
    except (OSError, subprocess.TimeoutExpired, RuntimeError):
        return result
    except UnicodeError:
        result["status"] = "runtime_error"
        return result
    observed = process.stdout.strip()
    if process.returncode != 0 or observed not in {"conditions_satisfied", "blocked"}:
        result["status"] = "runtime_error"
        return result
    result["lean_outcome"] = observed
    result["status"] = "model_agreement" if observed == expected else "mismatch"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("inventory")
    scan.add_argument("--fail-on-drift", action="store_true")
    scan.add_argument("--output", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "inventory":
            result = inventory()
            rendered = json.dumps(result, indent=2) + "\n"
            if args.output:
                args.output.write_text(rendered, encoding="utf-8")
            else:
                print(rendered, end="")
            return int(args.fail_on_drift and any(result["counts"].get(s, 0) for s in ("stale_candidate", "removed_source_rule")))
        result = verify(read_json(args.input))
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "model_agreement" else 2
    except (ValueError, OSError, TypeError, KeyError) as error:
        print(json.dumps({"status": "invalid_input_or_inventory", "error_type": type(error).__name__,
                          "human_review_required": True, "completion_authorised": False,
                          "legal_interpretation_verified": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
