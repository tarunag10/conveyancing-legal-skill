#!/usr/bin/env python3
"""Fail when release documentation drifts from `conveyancing validate`.

Compares the version and merged inventory counts reported by the validator with
the claims in README.md and docs/FEATURE_INVENTORY.md, plus the version metadata
used by the release workflow. Exit status 1 on any missing or mismatched claim.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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
    readme_path = (args.readme or root / "README.md").resolve()
    inventory_path = (args.inventory or root / "docs" / "FEATURE_INVENTORY.md").resolve()
    readme = readme_path.read_text(encoding="utf-8")
    inventory = inventory_path.read_text(encoding="utf-8")

    data = validate(root)
    version = str(data["version"])
    counts = {key: int(value) for key, value in data["counts"].items()}
    errors: list[str] = []

    def expect(label: str, pattern: str, text: str, expected: int, group: int = 1) -> None:
        match = re.search(pattern, text, re.MULTILINE | re.DOTALL)
        if not match:
            errors.append(f"{label}: expected claim not found")
            return
        actual = int(match.group(group))
        if actual != expected:
            errors.append(f"{label}: document says {actual}, validate says {expected}")

    def expect_version(label: str, actual: object) -> None:
        if str(actual) != version:
            errors.append(f"{label}: document says {actual}, validate says {version}")

    # Version metadata that the tag and ZIP carry.
    source_version = re.search(r"\*\*Source version:\*\*\s*([0-9]+\.[0-9]+\.[0-9]+)", readme)
    expect_version("README source version", source_version.group(1) if source_version else "missing")
    for found in sorted(set(re.findall(r"conveyancing-legal-skill-v([0-9]+\.[0-9]+\.[0-9]+)", readme))):
        expect_version("README artifact filename", found)
    for found in sorted(set(re.findall(r"/releases/tag/v([0-9]+\.[0-9]+\.[0-9]+)", readme))):
        expect_version("README release link", found)

    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    first_heading = changelog.splitlines()[0] if changelog else ""
    heading_version = re.match(r"#\s+v?([0-9]+\.[0-9]+\.[0-9]+)", first_heading)
    expect_version("CHANGELOG first heading", heading_version.group(1) if heading_version else "missing")

    expect_version("pyproject.toml", tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"])
    for manifest in ("plugin.json", ".codex-plugin/plugin.json"):
        expect_version(manifest, json.loads((root / manifest).read_text(encoding="utf-8"))["version"])
    runtime = (root / "src" / "conveyancing_skill" / "__init__.py").read_text(encoding="utf-8")
    runtime_version = re.search(r"__version__\s*=\s*[\"']([^\"']+)", runtime)
    expect_version("runtime __version__", runtime_version.group(1) if runtime_version else "missing")

    # README counts: top summary and every later count-bearing statement.
    expect("README top summary forms", r"package includes\s+(\d+)\s+form entries", readme, counts["forms"])
    expect("README top summary sources", r"package includes\s+\d+\s+form entries,\s*(\d+)\s+source records", readme, counts["sources"])
    expect("README top summary rules", r"\d+\s+source records,\s*(\d+)\s+rule records", readme, counts["rules"])
    expect("README top summary profiles", r"(\d+)\s+workflow profiles", readme, counts["profiles"])
    expect("README top summary stages", r"workflow profiles[^.]*?and\s+(\d+)\s+stages", readme, counts["stages"])
    expect("README forms bullet", r"\*\*(\d+) indexed forms\*\*", readme, counts["forms"])
    expect("README sources bullet", r"\*\*(\d+) authoritative source records\*\*", readme, counts["sources"])
    expect("README rules bullet", r"\*\*(\d+) indexed legal rules\*\*", readme, counts["rules"])
    expect("README profiles bullet", r"\*\*(\d+) transaction profiles\*\*", readme, counts["profiles"])
    expect("README profile selection", r"Select one of (\d+) profiles", readme, counts["profiles"])
    expect("README repository layout stages", r"(\d+) stages and \d+ transaction profiles", readme, counts["stages"])
    expect("README repository layout profiles", r"\d+ stages and (\d+) transaction profiles", readme, counts["profiles"])

    # Feature inventory counts.
    expect("feature inventory stages", r"\|\s*(\d+)\s+end-to-end conveyancing stages\s*\|", inventory, counts["stages"])
    expect("feature inventory profiles", r"\|\s*(\d+)\s+matter-specific profiles\s*\|", inventory, counts["profiles"])
    expect("feature inventory forms", r"\|\s*Forms library \((\d+) entries\)\s*\|", inventory, counts["forms"])
    expect("feature inventory sources", r"\|\s*Dated source registry \((\d+)\)\s*\|", inventory, counts["sources"])
    expect("feature inventory rules", r"(\d+)\s+rule records indexed", inventory, counts["rules"])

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
