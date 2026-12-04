# SDLT implementation verification: 4 December 2026

Candidate 0.6.2; base a2f39ecabaa83c2ef57054f79b16fc7b899791c7. Prepared for solicitor/maintainer review. Not a professional approval.

## Delivered

- `src/conveyancing_skill/sdlt.py`: separate individual A-D and attributed-spouse assessment, evidence-reference audit, no arithmetic where unresolved, UK presence threshold, pending-sale/refund guidance and source pointers.
- CLI `sdlt-assess`; standalone module returns exit 2 on unresolved eligibility.
- `templates/SDLT_CLIENT_QUESTIONNAIRE.md`; `docs/SDLT_JOINT_PURCHASERS.md` includes a solicitor review record and £300,000 worked computation.
- Dated official-source research record and monitored source entries; England-only scoped rate check metadata. Wales/global dates unchanged.
- Canonical instructions, portable plugin launcher, ChatGPT adapter, router and candidate manifests aligned at 0.6.2. Includes existing PG85 source changes. Building safety and other specialist gates retained.

## Executed checks

| Check | Result |
|---|---|
| Full `PYTHONPATH=src python -m unittest discover -s tests -v` | 280 tests passed |
| New `test_sdlt.py` | 26 test methods passed, including parameterised boundary/exception cases |
| `python -m conveyancing_skill.cli validate` | PASS, 83 sources / 63 rules / 100 forms / 15 stages / 39 profiles |
| Synthetic joint buyer CLI | higher, £20,000; pending solicitor review |
| Supported all-standard synthetic variant | £5,000 |
| Wales ordinary £300,000 arithmetic | £4,500; separate LTT eligibility required |
| Wheel build `pip wheel --no-deps --no-build-isolation .` | PASS |
| Isolated extracted wheel runtime, away from checkout | PASS; bundled rate data found and £20,000 example reproduced |
| Candidate source/plugin archive integrity, required files, extraction, manifest/runtime consistency | PASS using repository `tools/package_release.py --working-tree --version 0.6.2` |
| Whitespace `git diff --check` | PASS |

Initial full-suite run found one pre-existing stale TA6 test assertion expecting “not new-build” while the unchanged main-branch record says “not intended for new-build”. Corrected the assertion to the actual phrase, preserving the same new-build limitation and all other assertions. No TA6 legal guidance was changed.

Registry validation retains warnings about old global tax check dates, form binaries and the difference between structure and legal verification. These warnings are intentional. The England-specific update does not imply Welsh rates were freshly verified. Legislation.gov.uk showed consolidated known-in-force coverage through 26 November 2026; current HMRC pages were cross-checked, but complete legislative currency is not warranted.

## Limits and review required

References are mandatory provenance, not machine validation of client evidence. The engine does not inspect underlying documents or independently prove absent worldwide interests. Replacement/legal ownership predicates summarise documented legal assessments; an authorised practitioner must check them. The automatic route intentionally stops for nonresident/deemed-resident cases, reliefs, trusts, minors, companies, inherited-interest exceptions, intra-spouse transfers, divorce orders, existing-share increases, mixed/linked/multiple-dwelling transactions, rent and transitions. It gives source-backed enquiries and refund guidance rather than automatically deciding those exceptions or filing claims.

No real client facts were used. All human decisions remain pending. A source commit and candidate archive do not update the separately installed private ChatGPT plugin. No release tag, external filing, tax payment or professional certification is part of this change. Commit/push was subsequently authorised by the user; installed-plugin publishing remains outside this delivery.
