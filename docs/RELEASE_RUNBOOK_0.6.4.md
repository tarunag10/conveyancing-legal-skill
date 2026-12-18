# v0.6.4 tag and publish runbook (historical)

**Status:** historical; superseded by [`docs/RELEASE_RUNBOOK_0.6.10.md`](RELEASE_RUNBOOK_0.6.10.md). The `v0.6.4` tag and GitHub release already exist. The tag points at commit `abc8e52` and the release was published on 5 December 2026. That release predates this runbook and does not contain it; do not tag or publish v0.6.4 again.  
**Scope:** the steps below are kept as the intended procedure from 9 December 2026 only. They were not the procedure used for the published v0.6.4 release.

## Preconditions

Run from the repository root. The working tree must be clean and this file must be tracked.

```bash
git status --porcelain                       # expect: empty
git ls-files docs/RELEASE_RUNBOOK_0.6.4.md    # expect: this file
git rev-parse HEAD                            # record as RELEASE_COMMIT
```

Do not tag an earlier commit: the tag must include the release-document checker and this runbook.

## 1. Preflight

```bash
RELEASE_COMMIT="$(git rev-parse HEAD)"

PYTHONPATH=src python tools/check_release_docs.py
# expect: PASS (version 0.6.4; 83 sources, 63 rules, 100 forms, 15 stages, 39 profiles)

PYTHONPATH=src python -m conveyancing_skill.cli validate
# expect: PASS, 0.6.4, the same counts

PYTHONPATH=src python -m unittest discover -s tests
# expect: Ran 348 tests ... OK (skipped=6)

python tools/package_release.py \
  --ref "$RELEASE_COMMIT" --version 0.6.4 \
  --output dist/conveyancing-legal-skill-v0.6.4.zip

unzip -Z1 dist/conveyancing-legal-skill-v0.6.4.zip | grep -vc '/$'   # 452 files
unzip -Z1 dist/conveyancing-legal-skill-v0.6.4.zip | wc -l           # 541 entries
```

The tag-built archive has **452 file entries** and **89 directory entries**: **541 `unzip -Z1` entries** in total, including this runbook. `unzip -l` also counts directory entries, so use `unzip -Z1` for the count.

```bash
git fetch origin --prune --tags
git merge-base --is-ancestor origin/main HEAD || echo "STOP: origin/main has diverged"
git ls-remote --tags origin 'refs/tags/v0.6.4*'   # expect: empty
gh release view v0.6.4                            # expect: not found
```

If `origin/main` has moved, rebase onto it, rerun every preflight gate and package check, and use the new HEAD as the release commit. Do not force-push.

## 2. Push the release commit to main

```bash
git push --dry-run origin HEAD:main
git push origin HEAD:main
```

In this Cloud workspace the authenticated equivalent is `cloud_git push` with `branch="main"`. If `main` is protected, push the feature branch and merge a pull request, then tag the merged `origin/main` commit after rerunning the gates.

```bash
git fetch origin
test "$(git rev-parse origin/main)" = "$RELEASE_COMMIT" && echo "main = release commit"
```

## 3. Create and push the annotated tag

```bash
git tag -a v0.6.4 -m "Conveyancing Legal Skill v0.6.4" "$RELEASE_COMMIT"
git cat-file -t v0.6.4                    # expect: tag
git rev-parse 'v0.6.4^{commit}'           # expect: RELEASE_COMMIT
git push origin refs/tags/v0.6.4
```

Do **not** use `git push --tags` and never force. Pushing the tag triggers `.github/workflows/release.yml`, which checks the tag and manifests, runs the release-document check, validates and tests, rebuilds the ZIP from the tag, and publishes the ZIP and checksum.

If terminal Git cannot push the tag, create the release server-side with `gh release create v0.6.4 --target "$RELEASE_COMMIT" ...` and let the `release: published` workflow run.

## 4. Watch the release workflow

```bash
RUN_ID="$(gh run list --workflow release.yml --event push --limit 10 \
  --json databaseId,headBranch \
  --jq '.[] | select(.headBranch=="v0.6.4") | .databaseId' | head -1)"

gh run watch "$RUN_ID" --exit-status
gh run view "$RUN_ID" --log | grep -E "Release documentation check|Verified dist/|SHA-256"

SHA="$(git rev-parse 'v0.6.4^{commit}')"
gh run list --commit "$SHA" --json workflowName,status,conclusion,headBranch
```

Every workflow for the tag commit must be successful.

## 5. Verify the release and assets

```bash
gh release view v0.6.4 \
  --json tagName,isDraft,isPrerelease,url,assets \
  --jq '{tag:.tagName,draft:.isDraft,prerelease:.isPrerelease,url:.url,assets:[.assets[].name]}'
```

Expect `draft: false`, `prerelease: false`, and exactly:

```text
conveyancing-legal-skill-v0.6.4.zip
conveyancing-legal-skill-v0.6.4.zip.sha256
```

```bash
tmp="$(mktemp -d)"
gh release download v0.6.4 --dir "$tmp"
(cd "$tmp" && sha256sum -c conveyancing-legal-skill-v0.6.4.zip.sha256)

ZIP="$tmp/conveyancing-legal-skill-v0.6.4.zip"
unzip -Z1 "$ZIP" | grep -vc '/$'   # 452 files
unzip -Z1 "$ZIP" | wc -l           # 541 entries (452 files + 89 dirs)
sha256sum "$ZIP"
gh run view "$RUN_ID" --log | grep "SHA-256"   # must match the published checksum
```

## 6. Verify archive contents

```bash
P=conveyancing-legal-skill-v0.6.4

unzip -l "$ZIP" | grep -E "tools/check_release_docs.py|workflows/release.yml|RELEASE_RUNBOOK_0.6.4.md"

unzip -p "$ZIP" "$P/plugin.json"                         | grep -F '"version": "0.6.4"'
unzip -p "$ZIP" "$P/.codex-plugin/plugin.json"           | grep -F '"version": "0.6.4"'
unzip -p "$ZIP" "$P/pyproject.toml"                      | grep -F 'version = "0.6.4"'
unzip -p "$ZIP" "$P/src/conveyancing_skill/__init__.py"  | grep -F '0.6.4'
unzip -p "$ZIP" "$P/README.md"                           | grep -F '**Source version:** 0.6.4'
unzip -p "$ZIP" "$P/README.md"                           | grep -F '**100 indexed forms**'
unzip -p "$ZIP" "$P/README.md"                           | grep -F '**83 authoritative source records** and **63 indexed legal rules**'
unzip -p "$ZIP" "$P/CHANGELOG.md" | head -1
# expect: # 0.6.4 — 5 December 2026 (seller freehold workflow)

unzip -Z1 "$ZIP" | grep -Ei '\.env$|private-matters|client-documents|\.venv|__pycache__' \
  && echo "STOP: excluded path present" \
  || echo "no excluded paths"
```

## 7. Verify tag provenance and a clean clone

```bash
git fetch origin --tags

test "$(git rev-parse 'v0.6.4^{commit}')" = "$(git rev-parse origin/main)" \
  && echo "tag points at main tip" \
  || echo "STOP: tag is not on main"

git ls-remote origin refs/tags/v0.6.4 'refs/tags/v0.6.4^{}'

vc="$(mktemp -d)"
git clone --depth 1 --branch v0.6.4 \
  https://github.com/tarunag10/ew-conveyancing-legal.git "$vc/repo"
cd "$vc/repo"

python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[documents,ocr]'

PYTHONPATH=src python tools/check_release_docs.py
# expect: PASS, 0.6.4

PYTHONPATH=src python -m unittest discover -s tests
# expect: Ran 348 tests ... OK (skipped=6)

PYTHONPATH=src python -m conveyancing_skill.cli validate
# expect: PASS, 0.6.4, 83 sources / 63 rules / 100 forms / 15 stages / 39 profiles

git status --porcelain
# expect: empty
```

## Stop conditions

- **Diverged `origin/main`:** rebase, rerun all gates, use the new commit; never force.
- **Tag already exists:** stop and inspect; do not move or delete it without an explicit decision.
- **Release workflow fails:** inspect `gh run view "$RUN_ID" --log-failed` and rerun the workflow. Do not upload a local `dist/` ZIP by hand.
- **Checksum, archive count, manifest version, tag provenance or clean-clone test fails:** treat the release as unverified. Removing a published release or tag is destructive and requires an explicit decision.

## Notes

- The local `dist/` ZIP is a verification build. The workflow rebuilds from the tag and publishes its own ZIP and checksum; use only those published assets.
- The archive counts above apply only while the release commit contains 451 files other than this runbook, making 452 with it, and 89 directories. Recount after any further commit.
- The published v0.6.4 ZIP was built from tag commit `abc8e52`, not from the commit described by this runbook. It contains 354 files, 72 directories and 426 `unzip -Z1` entries, and includes `docs/RELEASE_RUNBOOK_0.6.3.md`. Its SHA-256 is `20571a364e3eb8498058a16ae8f28a80441075920e80bde6af139ea2ecc9048b`.
- Validation and tests are software checks only. They are not legal verification, lender approval or solicitor sign-off.
