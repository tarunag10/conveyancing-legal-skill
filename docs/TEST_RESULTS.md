# Validation after PR #49 (PG67/PG19 preflight)

18 December 2026, PR #49 branch rebased on main commit `f502bf4`: `REQUIRE_STRUCTURED_PDF=1 python -m unittest discover -s tests` with the full extras ran **497 tests: OK (skipped=7)**. `tools/check_release_docs.py` returned PASS at 0.6.10 with **66 rules** (up from 63), 83 sources, 100 forms, 15 stages and 39 profiles; `conveyancing validate` returned PASS. These are software checks only; qualified solicitor review of the PG67/PG19 change remains pending and is not implied by this record.

# Source validation: 0.6.10 (before PR #49)

15 December 2026, commit `e05ded697dbadbab87ad0136cdc304ac144c5878` (main after PR #48): local `PYTHONPATH=src .venv/bin/python -m unittest discover -s tests` on Python 3.12 with only the `documents` extra installed ran **483 tests: OK (skipped=24)**. The skips need optional local tools or settings: Tesseract, `pdftoppm`, Pillow, pdfplumber, `HMLR_WORD_SOURCE_DIR` for official Word render tests, and POSIX publication checks. GitHub `Offline skill verification` passed all six jobs (tests on 3.10/3.11/3.12, quality, audit, wheel) and CodeQL `Analyze Python` passed for this commit. `PYTHONPATH=src python3 tools/check_release_docs.py` returned PASS at 0.6.10 (83 sources, 63 rules, 100 forms, 15 stages, 39 profiles), and `conveyancing validate` returned PASS with the same counts. These are software and packaging checks only; none is legal approval.

# 0.6.4 tree validation after the release-document update

9 December 2026, commit `ae8937a` (then the 0.6.4 main tree, later superseded by 0.6.5–0.6.10): `python -m unittest discover -s tests` ran **348 tests: OK (skipped=6)** locally with the `documents` extra. A `HEAD`-mode package build produced **452 file entries**, **89 directory entries** and **541 `unzip -Z1` entries**; `tools/check_release_docs.py` returned PASS. This is a historical record only; it does not describe the current source.

# Main-branch verification before agent-team addition

8 December 2026, commit `1d5fd47c10ebb18ad669e790fac8fecd13782b68`: GitHub Actions [Offline skill verification](https://github.com/tarunag10/conveyancing-legal-skill/actions/runs/48134322094) succeeded; Python 3.12 reported 320 tests (318 passed, two skipped), with Python 3.10 and 3.11 jobs, quality, dependency audit and wheel build successful. This is a historical baseline, not the result for later changes. New agent-team eval-grader tests are offline; no live-model evaluation or expert legal review has been executed by this record.

# 0.6.4 release validation (historical)

5 December 2026, after merging the v0.6.4 registered freehold seller workflow: `python -m unittest discover -s tests` ran **299 tests: OK (skipped=2)**, and `tools/check_release_docs.py`, ruff, mypy, the registry validator and a `--ref HEAD` package build all passed locally at version 0.6.4. The GitHub `Offline skill verification` run passed all six jobs (tests on 3.10/3.11/3.12, quality, audit, wheel) and the CodeQL `Analyze Python` job passed for commit `a57a78e`. These checks cover software behaviour and packaging only; none of them is legal approval.

# 0.6.3 release validation

5 December 2026 (source prepared for the `v0.6.3` release; not tagged or published at the time of this record): with optional `documents` and `ocr` dependencies installed, `python -m unittest discover -s tests` ran **295 tests: OK (skipped=2)**. The two skips require a local Tesseract installation; the new OCR failure-path tests ran. `ruff check src tools tests`, `mypy tools/check_release_docs.py tools/package_release.py`, `pip-audit --skip-editable`, a wheel build and isolated wheel install, and YAML parsing of every workflow also passed locally. `python -m conveyancing_skill.cli validate` returned **PASS** at version 0.6.3 with merged counts of **83 sources, 63 rules, 100 forms, 15 stages and 39 profiles**. `tools/package_release.py --working-tree --version 0.6.3` built the source ZIP, confirmed the two plugin manifests and runtime version match `pyproject.toml`, checked required members and extraction, and wrote a SHA-256 checksum. These checks cover software behaviour, package structure and metadata consistency only; they do not validate legal propositions, current lender instructions, form binaries or Word layout, and no solicitor approval is recorded.

# Historical release validation: 0.1.6

9 November 2026: 58 unittest methods passed, including the existing 48 tests with newly supplied synthetic inputs and 10 regression tests. Registry validation passed: 98 forms, 51 sources, 33 rules, 28 profiles, 15 stages. Reference-bundle wheel build and isolated installation validation passed. These checks do not validate legal propositions, current lender instructions, prescribed form binaries, rendered Word layout or fresh-host behaviour. No new formal accessibility certification is claimed.

The original installed 0.1.5 package failed with 2 test failures and 19 errors due to absent adapter/example/fixture files. The older report below is preserved as historical build information and was not reproducible from that installed package.

# Build and validation record

**Research baseline and validation date:** 27 October 2026.

## What was executed

- `python -m compileall -q src tests tools`: passed.
- `python -m pip install -e . --no-build-isolation --no-deps -q`: passed in the build environment.
- `conveyancing validate`: `status: PASS`, 0 errors; **one explicit scope warning** that rule opinions, signed originals, per-lender requirements and downloadable form versions are not certified by automated validation.
- `python -m unittest discover -s tests -v`: **48 tests passed**, covering fictional transaction scenarios, negative safety tests and actual CLI entry points.
- `conveyancing source-watch --limit 3 --output ...`: passed in no-network mode. Live source monitoring was **not activated**, and no background monitoring was configured.
- `conveyancing forms MR01`: returns the official Companies House charge registration entry.
- `conveyancing to-docx examples/fictional-historic-charge-report.md examples/fictional-historic-charge-report.docx`: passed; both rendered pages were manually inspected for layout.
- `python /home/oai/skills/docx/scripts/a11y_audit.py examples/fictional-historic-charge-report.docx`: completed with 0 high, 0 medium and 0 low findings.

## Scope of evidence

Tests exercise code behaviour and fictional fixtures, not the truth of original matter documents, their lawful execution, live HMLR acceptance, the state of legal commencement, source publisher availability after the baseline date, current lender-specific instructions, or actual installation in each supported AI host.

The Word example is a **fictional original report**, not an official prescribed form. No file in this project contains client funds, confidential client files, or authenticated lender certificates.

## Prerequisites for operational adoption

Before live client use, verify individual form binaries and revisions, supervise current legal research, check the applicable lender instructions, perform firm security assessment, and undertake user acceptance testing with the exact host application and its enabled tools. See `docs/VALIDATION_AND_LIMITATIONS.md` and `docs/FEATURE_INVENTORY.md`.

