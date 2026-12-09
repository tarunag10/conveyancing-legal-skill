#!/usr/bin/env python3
"""Build a source ZIP from a Git commit and verify it can be read and extracted."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10; install the dev extra
    import tomli as tomllib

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
    ref: str | None = None
    if args.working_tree:
        tracked = git("ls-files", "--cached", "--others", "--exclude-standard").decode().splitlines()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as package:
            for name in sorted(set(tracked)):
                path = ROOT / name
                if path.is_symlink() or path.resolve() != path:
                    raise ValueError(f"Symlinked worktree path is not distributable: {name}")
                if path.is_file():
                    package.write(path, f"{prefix}{name}")
        archive = buffer.getvalue()
        commit_label = git("rev-parse", "HEAD").decode().strip() + " (working tree; may include uncommitted changes)"
    else:
        ref = git("rev-parse", "--verify", f"{args.ref}^{{commit}}").decode().strip()
        archive = git("archive", "--format=zip", f"--prefix={prefix}", ref)
        commit_label = ref
    def read_member(path: str) -> bytes:
        """Read release metadata from the packaged ref, or disk for a working-tree build."""
        if ref is None:
            return (ROOT / path).read_bytes()
        return git("show", f"{ref}:{path}")

    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        bad_member = package.testzip()
        if bad_member:
            raise RuntimeError(f"Corrupt ZIP member: {bad_member}")
        if any(stat.S_ISLNK(info.external_attr >> 16) for info in package.infolist()):
            raise ValueError("Symlinked release members are not supported")
        member_names = set(package.namelist())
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
        missing = required - member_names
        if missing:
            raise RuntimeError(f"ZIP is missing required paths: {sorted(missing)}")

        package_version = tomllib.loads(read_member("pyproject.toml").decode("utf-8"))["project"]["version"]
        compatible_manifests = ("plugin.json", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json",
                                ".cursor-plugin/plugin.json", "gemini-extension.json")
        plugin_versions = [
            json.loads(read_member(path).decode("utf-8"))["version"]
            for path in compatible_manifests if f"{prefix}{path}" in member_names
        ]
        if any(version != package_version for version in plugin_versions):
            raise RuntimeError(f"Manifest version mismatch: pyproject={package_version}, plugin manifests={plugin_versions}")
        version_module = read_member("src/conveyancing_skill/__init__.py").decode("utf-8")
        match = re.search(r'^__version__\s*=\s*["\']([^"\']+)', version_module, re.M)
        if not match or match.group(1) != package_version:
            raise RuntimeError(f"Runtime version does not match package metadata {package_version}")
        if package_version != args.version:
            raise RuntimeError(f"Requested archive version {args.version} does not match package metadata {package_version}")
        with tempfile.TemporaryDirectory(prefix="conveyancing-release-") as temp_dir:
            package.extractall(temp_dir)
            extracted_root = Path(temp_dir) / prefix.rstrip("/")
            if not (extracted_root / "LICENSE").is_file():
                raise RuntimeError("ZIP extraction check failed")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(archive).hexdigest()
    checksum_path = args.output.with_suffix(args.output.suffix + ".sha256")
    marker = f"{digest}  {args.output.name}\n".encode("utf-8")
    if "\n" in args.output.name or "\r" in args.output.name:
        raise ValueError("Archive names must be single-line")
    if os.path.lexists(args.output):
        if args.output.is_symlink() or not args.output.is_file() or args.output.read_bytes() != archive:
            raise FileExistsError("Existing release archive differs; choose a new output path")
    # Outputs are immutable. Visible archive always has a matching checksum;
    # if interrupted after linking only the checksum, retry with the same ref.
    with tempfile.TemporaryDirectory(prefix=".release-", dir=args.output.parent) as staged:
        pending = Path(staged)
        for path, data in ((pending / "archive", archive), (pending / "checksum", marker)):
            with path.open("xb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
        try:
            os.link(pending / "checksum", checksum_path)
        except FileExistsError:
            if checksum_path.is_symlink() or not checksum_path.is_file() or checksum_path.read_bytes() != marker:
                raise FileExistsError("Existing release checksum differs; choose a new output path") from None
        try:
            os.link(pending / "archive", args.output)
        except FileExistsError:
            if args.output.is_symlink() or not args.output.is_file() or args.output.read_bytes() != archive:
                raise FileExistsError("Existing release archive differs; choose a new output path") from None
    print(f"Verified {args.output} ({len(archive)} bytes)")
    print(f"SHA-256: {digest}")
    print(f"Source commit: {commit_label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
