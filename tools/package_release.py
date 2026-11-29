#!/usr/bin/env python3
"""Build a source ZIP from a Git commit and verify it can be read and extracted."""

from __future__ import annotations

import argparse
import hashlib
import io
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="ZIP output path")
    parser.add_argument("--ref", default="HEAD", help="Git ref to package (default: HEAD)")
    parser.add_argument("--working-tree", action="store_true", help="Package tracked and non-ignored untracked working-tree files, including local edits")
    parser.add_argument("--version", required=True, help="Package version, e.g. 0.1.0")
    args = parser.parse_args()

    if args.working_tree and args.ref != "HEAD":
        parser.error("--working-tree cannot be combined with a non-default --ref")
    prefix = f"conveyancing-legal-skill-v{args.version}/"
    if args.working_tree:
        names = git("ls-files", "--cached", "--others", "--exclude-standard").decode().splitlines()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as package:
            for name in sorted(set(names)):
                path = ROOT / name
                if path.is_file():
                    package.write(path, f"{prefix}{name}")
        archive = buffer.getvalue()
        commit = git("rev-parse", "HEAD").decode().strip() + " (working tree; may include uncommitted changes)"
    else:
        commit = git("rev-parse", "--verify", f"{args.ref}^{{commit}}").decode().strip()
        archive = git("archive", "--format=zip", f"--prefix={prefix}", commit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(archive)

    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        bad_member = package.testzip()
        if bad_member:
            raise RuntimeError(f"Corrupt ZIP member: {bad_member}")
        names = set(package.namelist())
        required = {
            f"{prefix}SKILL.md",
            f"{prefix}README.md",
            f"{prefix}LICENSE",
            f"{prefix}core/OPERATING_STANDARD.md",
            f"{prefix}src/conveyancing_skill/cli.py",
            f"{prefix}tests/test_engine.py",
            f"{prefix}adapters/chatgpt/PROJECT_INSTRUCTIONS.md",
            f"{prefix}plugin.json",
            f"{prefix}.codex-plugin/plugin.json",
            f"{prefix}.agents/plugins/marketplace.json",
            f"{prefix}.agents/skills/conveyancing-legal/SKILL.md",
            f"{prefix}.claude/skills/conveyancing-legal/SKILL.md",
            f"{prefix}.cursor/rules/conveyancing.mdc",
            f"{prefix}.gemini/skills/conveyancing-legal/SKILL.md",
            f"{prefix}docs/source-verification/2026-11-29-tr1-and-lender-handbook.md",
        }
        missing = required - names
        if missing:
            raise RuntimeError(f"ZIP is missing required paths: {sorted(missing)}")
        import json
        import tomllib

        package_version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
        plugin_versions = [json.loads((ROOT / path).read_text(encoding="utf-8"))["version"] for path in ("plugin.json", ".codex-plugin/plugin.json")]
        if any(version != package_version for version in plugin_versions):
            raise RuntimeError(f"Manifest version mismatch: pyproject={package_version}, plugin manifests={plugin_versions}")
        version_module = (ROOT / "src/conveyancing_skill/__init__.py").read_text(encoding="utf-8")
        match = re.search(r'^__version__\s*=\s*[\"\']([^\"\']+)', version_module, re.M)
        if not match or match.group(1) != package_version:
            raise RuntimeError(f"Runtime version does not match package metadata {package_version}")
        if package_version != args.version:
            raise RuntimeError(f"Requested archive version {args.version} does not match package metadata {package_version}")
        with tempfile.TemporaryDirectory(prefix="conveyancing-release-") as temp_dir:
            package.extractall(temp_dir)
            extracted_root = Path(temp_dir) / prefix.rstrip("/")
            if not (extracted_root / "LICENSE").is_file():
                raise RuntimeError("ZIP extraction check failed")

    digest = hashlib.sha256(archive).hexdigest()
    checksum_path = args.output.with_suffix(args.output.suffix + ".sha256")
    checksum_path.write_text(f"{digest}  {args.output.name}\n", encoding="utf-8")
    print(f"Verified {args.output} ({len(archive)} bytes)")
    print(f"SHA-256: {digest}")
    print(f"Source commit: {commit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
