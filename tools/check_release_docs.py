#!/usr/bin/env python3
"""Fail when README or feature-inventory claims drift from `conveyancing validate`.

Scans every count-bearing statement for each inventory metric rather than
matching whole sentences, so ordinary rewording does not break the release but
a stale number anywhere in the two documents does. Version metadata in the
package manifests is checked separately by the release workflow.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

README_CLAIMS = {
    "forms": r"(\d+)\s+(?:indexed\s+)?forms?\b",
    "sources": r"(\d+)\s+(?:authoritative\s+)?source records?\b",
    "rules": r"(\d+)\s+(?:indexed\s+)?(?:legal\s+)?rules?\b",
    "profiles": r"(\d+)\s+(?:workflow|transaction|matter-specific)?\s*profiles?\b",
    "stages": r"(\d+)\s+(?:workflow\s+)?stages?\b",
}

INVENTORY_CLAIMS = {
    "forms": r"forms library \((\d+)\s+entries?\)",
    "sources": r"source registry \((\d+)\)",
    "rules": r"(\d+)\s+rule records?\b",
    "profiles": r"(\d+)\s+matter-specific profiles?\b",
    "stages": r"(\d+)\s+end-to-end conveyancing stages?\b",
}

VERSION_CLAIMS = {
    "README source version": r"\*\*Source version:\*\*\s*([0-9]+\.[0-9]+\.[0-9]+)",
    "README artifact filename": r"conveyancing-legal-skill-v([0-9]+\.[0-9]+\.[0-9]+)",
    "README release link": r"/releases/tag/v([0-9]+\.[0-9]+\.[0-9]+)",
}


def validate(root: Path) -> dict:
    env = dict(os.environ)
    source = str(root / "src")
    env["PYTHONPATH"] = source + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run(
        [sys.executable, "-m", "conveyancing_skill.cli", "validate"],
        cwd=root,
        env=env,
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        raise SystemExit(f"conveyancing validate failed:\n{proc.stderr or proc.stdout}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"could not parse conveyancing validate output: {exc}\n{proc.stdout[:500]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root used to run the validator")
    parser.add_argument("--readme", type=Path, help="Override README.md path")
    parser.add_argument("--inventory", type=Path, help="Override docs/FEATURE_INVENTORY.md path")
    args = parser.parse_args()

    root = args.root.resolve()
    readme = (args.readme or root / "README.md").resolve().read_text(encoding="utf-8")
    inventory = (args.inventory or root / "docs" / "FEATURE_INVENTORY.md").resolve().read_text(encoding="utf-8")

    data = validate(root)
    version = str(data["version"])
    counts = {key: int(value) for key, value in data["counts"].items()}
    errors: list[str] = []

    for label, pattern in VERSION_CLAIMS.items():
        found = sorted(set(re.findall(pattern, readme)))
        if not found:
            errors.append(f"{label}: no version claim found")
        for value in found:
            if value != version:
                errors.append(f"{label}: document says {value}, validate says {version}")

    for document, text, patterns in (
        ("README.md", readme, README_CLAIMS),
        ("docs/FEATURE_INVENTORY.md", inventory, INVENTORY_CLAIMS),
    ):
        for metric, pattern in patterns.items():
            found = sorted(set(re.findall(pattern, text, re.IGNORECASE)), key=int)
            if not found:
                errors.append(f"{document} {metric}: no claim found")
            for value in found:
                if int(value) != counts[metric]:
                    errors.append(f"{document} {metric}: document says {value}, validate says {counts[metric]}")

    if errors:
        print("Release documentation check: FAIL", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    print(
        "Release documentation check: PASS "
        f"(version {version}; {counts['sources']} sources, {counts['rules']} rules, "
        f"{counts['forms']} forms, {counts['stages']} stages, {counts['profiles']} profiles)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
