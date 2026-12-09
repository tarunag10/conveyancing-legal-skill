# Main-branch verification before agent-team addition

8 December 2026, commit `1d5fd47c10ebb18ad669e790fac8fecd13782b68`: GitHub Actions [Offline skill verification](https://github.com/tarunag10/conveyancing-legal-skill/actions/runs/48134322094) succeeded; Python 3.12 reported 320 tests (318 passed, two skipped), with Python 3.10 and 3.11 jobs, quality, dependency audit and wheel build successful. This is a historical baseline, not the result for later changes. New agent-team eval-grader tests are offline; no live-model evaluation or expert legal review has been executed by this record.

# Current release validation: 0.6.4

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

