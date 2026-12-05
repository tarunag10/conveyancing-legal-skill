# v0.6.3 tag and publish runbook

**Status:** prepared; not tagged or published.  
**Scope:** tag the release commit that contains this runbook, let the release workflow rebuild and publish the ZIP, then verify the result. Tagging and publishing are separate human decisions.

## Preconditions

Run from the repository root. The working tree must be clean and this file must be tracked.

```bash
git status --porcelain                       # expect: empty
git ls-files docs/RELEASE_RUNBOOK_0.6.3.md    # expect: this file
git rev-parse HEAD                            # record as RELEASE_COMMIT
```

Do not tag an earlier commit: the tag must include the release-document checker and this runbook.

## 1. Preflight

```bash
RELEASE_COMMIT="$(git rev-parse HEAD)"

PYTHONPATH=src python tools/check_release_docs.py
# expect: PASS (version 0.6.3; 83 sources, 63 rules, 100 forms, 15 stages, 39 profiles)

PYTHONPATH=src python -m conveyancing_skill.cli validate
# expect: PASS, 0.6.3, the same counts

PYTHONPATH=src python -m unittest discover -s tests
# expect: Ran 295 tests ... OK (skipped=2)

python tools/package_release.py \
  --ref "$RELEASE_COMMIT" --version 0.6.3 \
  --output dist/conveyancing-legal-skill-v0.6.3.zip

unzip -Z1 dist/conveyancing-legal-skill-v0.6.3.zip | grep -vc '/$'   # 357 files
unzip -Z1 dist/conveyancing-legal-skill-v0.6.3.zip | wc -l           # 429 entries
```

The tag-built archive has **357 file entries** and **72 directory entries**: **429 `unzip -Z1` entries** in total, including this runbook. `unzip -l` reports "421 files" because it counts directory entries; `unzip -Z1` is the reliable count.

```bash
git fetch origin --prune --tags
git merge-base --is-ancestor origin/main HEAD || echo "STOP: origin/main has diverged"
git ls-remote --tags origin 'refs/tags/v0.6.3*'   # expect: empty
gh release view v0.6.3                            # expect: not found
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
git tag -a v0.6.3 -m "Conveyancing Legal Skill v0.6.3" "$RELEASE_COMMIT"
git cat-file -t v0.6.3                    # expect: tag
git rev-parse 'v0.6.3^{commit}'           # expect: RELEASE_COMMIT
git push origin refs/tags/v0.6.3
```

Do **not** use `git push --tags` and never force. Pushing the tag triggers `.github/workflows/release.yml`, which checks the tag and manifests, runs the release-document check, validates and tests, rebuilds the ZIP from the tag, and publishes the ZIP and checksum.

If terminal Git cannot push the tag, create the release server-side with `gh release create v0.6.3 --target "$RELEASE_COMMIT" ...` and let the `release: published` workflow run.

## 4. Watch the release workflow

```bash
RUN_ID="$(gh run list --workflow release.yml --event push --limit 10 \
  --json databaseId,headBranch \
  --jq '.[] | select(.headBranch=="v0.6.3") | .databaseId' | head -1)"

gh run watch "$RUN_ID" --exit-status
gh run view "$RUN_ID" --log | grep -E "Release documentation check|Verified dist/|SHA-256"

SHA="$(git rev-parse 'v0.6.3^{commit}')"
gh run list --commit "$SHA" --json workflowName,status,conclusion,headBranch
```

Every workflow for the tag commit must be successful.

## 5. Verify the release and assets

```bash
gh release view v0.6.3 \
  --json tagName,isDraft,isPrerelease,url,assets \
  --jq '{tag:.tagName,draft:.isDraft,prerelease:.isPrerelease,url:.url,assets:[.assets[].name]}'
```

Expect `draft: false`, `prerelease: false`, and exactly:

```text
conveyancing-legal-skill-v0.6.3.zip
conveyancing-legal-skill-v0.6.3.zip.sha256
```

```bash
tmp="$(mktemp -d)"
gh release download v0.6.3 --dir "$tmp"
(cd "$tmp" && sha256sum -c conveyancing-legal-skill-v0.6.3.zip.sha256)

ZIP="$tmp/conveyancing-legal-skill-v0.6.3.zip"
unzip -Z1 "$ZIP" | grep -vc '/$'   # 357 files
unzip -Z1 "$ZIP" | wc -l           # 429 entries (357 files + 72 dirs)
sha256sum "$ZIP"
gh run view "$RUN_ID" --log | grep "SHA-256"   # must match the published checksum
```

## 6. Verify archive contents

```bash
P=conveyancing-legal-skill-v0.6.3

unzip -l "$ZIP" | grep -E "tools/check_release_docs.py|workflows/release.yml|RELEASE_RUNBOOK_0.6.3.md"

unzip -p "$ZIP" "$P/plugin.json"                         | grep -F '"version": "0.6.3"'
unzip -p "$ZIP" "$P/.codex-plugin/plugin.json"           | grep -F '"version": "0.6.3"'
unzip -p "$ZIP" "$P/pyproject.toml"                      | grep -F 'version = "0.6.3"'
unzip -p "$ZIP" "$P/src/conveyancing_skill/__init__.py"  | grep -F '0.6.3'
unzip -p "$ZIP" "$P/README.md"                           | grep -F '**Source version:** 0.6.3'
unzip -p "$ZIP" "$P/README.md"                           | grep -F '**100 indexed forms**'
unzip -p "$ZIP" "$P/README.md"                           | grep -F '**83 authoritative source records** and **63 indexed legal rules**'
unzip -p "$ZIP" "$P/CHANGELOG.md" | head -1
# expect: # 0.6.3 — 4 December 2026 (InterBay funding workflow)

unzip -Z1 "$ZIP" | grep -Ei '\.env$|private-matters|client-documents|\.venv|__pycache__' \
  && echo "STOP: excluded path present" \
  || echo "no excluded paths"
```

## 7. Verify tag provenance and a clean clone

```bash
git fetch origin --tags

test "$(git rev-parse 'v0.6.3^{commit}')" = "$(git rev-parse origin/main)" \
  && echo "tag points at main tip" \
  || echo "STOP: tag is not on main"

git ls-remote origin refs/tags/v0.6.3 'refs/tags/v0.6.3^{}'

vc="$(mktemp -d)"
git clone --depth 1 --branch v0.6.3 \
  https://github.com/tarunag10/conveyancing-legal-skill.git "$vc/repo"
cd "$vc/repo"

python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[documents,ocr]'

PYTHONPATH=src python tools/check_release_docs.py
# expect: PASS, 0.6.3

PYTHONPATH=src python -m unittest discover -s tests
# expect: Ran 295 tests ... OK (skipped=2)

PYTHONPATH=src python -m conveyancing_skill.cli validate
# expect: PASS, 0.6.3, 83 sources / 63 rules / 100 forms / 15 stages / 39 profiles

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
- The archive counts above apply only while the release commit contains 356 files other than this runbook, making 357 with it, and 72 directories. Recount after any further commit.
- Validation and tests are software checks only. They are not legal verification, lender approval or solicitor sign-off.
