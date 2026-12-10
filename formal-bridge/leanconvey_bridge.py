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


def combined_registry(root: Path, paths: tuple[str, ...]) -> dict[str, dict]:
    result = {}
    for path in paths:
        records = index_records(read_json(root / path), "id")
        if result.keys() & records.keys():
            raise ValueError("duplicate ID across registry files")
        result.update(records)
    return result


def inventory(root: Path = ROOT, mapping_path: Path = HERE / "rule-mapping.json",
              baseline_path: Path = HERE / "knowledge-baseline.json") -> dict[str, Any]:
    by_id = combined_registry(root, ("knowledge/legislation/rules.json", "knowledge/building-safety/rules.json"))
    sources = combined_registry(root, ("knowledge/legislation/source-index.json", "knowledge/building-safety/sources.json"))
    baseline_snapshot = read_json(baseline_path)
    baseline_ids = baseline_snapshot["rule_ids"]
    baseline_files = baseline_snapshot["files"]
    if (not isinstance(baseline_ids, list) or any(not isinstance(i, str) or not i for i in baseline_ids)
            or len(set(baseline_ids)) != len(baseline_ids) or not isinstance(baseline_files, dict)
            or any(not isinstance(v, str) or re.fullmatch(r"[0-9a-f]{40}", v) is None for v in baseline_files.values())):
        raise ValueError("invalid technical knowledge baseline")
    baseline_ids = set(baseline_ids)
    mappings = read_json(mapping_path)["mappings"]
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
    for rule_id in sorted(by_id.keys() | by_mapping.keys() | baseline_ids):
        record = by_id.get(rule_id)
        mapping = by_mapping.get(rule_id)
        source_id = record.get("source_id") if record else None
        source = sources.get(source_id) if isinstance(source_id, str) else None
        if record is None:
            state = "removed_source_rule"
        elif mapping is None:
            state = "not_formalised" if rule_id in baseline_ids else "new_unformalised"
        elif digest(mapping["baseline"]) != digest(record) or source is None or digest(mapping["source_baseline"]) != digest(source):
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
    git_blobs = {}
    candidates = [root / "SKILL.md"]
    for folder in ("knowledge", "core"):
        candidates.extend(sorted((root / folder).rglob("*")))
    for p in candidates:
        if p.is_file() and not p.is_symlink():
            raw = p.read_bytes()
            name = p.relative_to(root).as_posix()
            manifest[name] = hashlib.sha256(raw).hexdigest()
            # Git blob identity is a change indicator, not a security proof.
            git_blobs[name] = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
    changed_paths = [{"path": name, "status": "added" if name not in baseline_files else
                      "removed" if name not in git_blobs else "modified"}
                     for name in sorted(git_blobs.keys() | baseline_files.keys())
                     if git_blobs.get(name) != baseline_files.get(name)]
    return {"schema_version": 1, "source_rule_count": len(by_id), "source_authority_count": len(sources),
            "counts": counts, "entries": entries, "knowledge_manifest": manifest,
            "knowledge_baseline_commit": baseline_snapshot.get("source_commit"),
            "changed_paths_since_baseline": changed_paths,
            "legal_review_required": True, "legally_verified_count": 0}


def validate_titles(titles: Any) -> list[str]:
    if (not isinstance(titles, list) or not 1 <= len(titles) <= 100
            or any(not isinstance(t, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,64}", t) is None for t in titles)
            or len(set(titles)) != len(titles)):
        raise ValueError("required titles must be unique nonempty synthetic identifiers")
    return titles


def schema_for_titles(titles: Any) -> dict:
    # JSON Schema cannot express cross-field key equality generically. A
    # specialised schema pins the independently established required title list.
    titles = validate_titles(titles)
    schema = read_json(HERE / "formalisation-schema.json")
    schema["properties"]["required_titles"]["const"] = titles
    schema["properties"]["title_evidence"] = {
        "type": "object", "required": titles, "additionalProperties": False,
        "properties": {title: {"$ref": "#/$defs/evidence"} for title in titles},
    }
    return schema


def has_drift(report: dict) -> bool:
    return bool(report["changed_paths_since_baseline"] or any(
        report["counts"].get(s, 0) for s in ("new_unformalised", "stale_candidate", "removed_source_rule")))


def validate(data: Any) -> list[str]:
    if not isinstance(data, dict) or set(data) != EXPECTED or type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("invalid input schema")
    titles, evidence = validate_titles(data["required_titles"]), data["title_evidence"]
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
        process = subprocess.run(["./formal/.lake/build/bin/leanconvey", "check-stdin"],
                                 cwd=ROOT, input=" ".join(states) + "\n", capture_output=True,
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
    schema = commands.add_parser("schema-for-titles")
    schema.add_argument("titles", type=Path)
    validate_only = commands.add_parser("validate")
    validate_only.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "schema-for-titles":
            print(json.dumps(schema_for_titles(read_json(args.titles)), indent=2))
            return 0
        if args.command == "validate":
            validate(read_json(args.input))
            print(json.dumps({"status": "input_structure_valid", "human_review_required": True,
                              "completion_authorised": False, "legal_interpretation_verified": False}))
            return 0
        if args.command == "inventory":
            result = inventory()
            rendered = json.dumps(result, indent=2) + "\n"
            if args.output:
                args.output.write_text(rendered, encoding="utf-8")
            else:
                print(rendered, end="")
            return int(args.fail_on_drift and has_drift(result))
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
