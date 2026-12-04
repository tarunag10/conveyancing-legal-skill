# Joint purchaser SDLT workflow (candidate 0.6.2)

Use for supervised England residential single-dwelling purchases. Wales stays on the separate WRA LTT route. Northern Ireland is outside this project's supported jurisdictions even though SDLT applies there. Sources checked 4 December 2026; recheck at use, exchange and effective date. Read `docs/source-verification/2026-12-04-sdlt-joint.md` for precise sources and limitations.

## Intake and evidence

Obtain a separate completed `templates/SDLT_CLIENT_QUESTIONNAIRE.md` from every purchaser. Identify all legal and beneficial purchasers and relevant spouses/civil partners, including non-purchasing spouses. Reconcile marriage/separation and ownership answers, transaction documents, declarations of trust, disposal completions, overseas documents, share valuations and UK presence records. A signed negative declaration can support an absence of interests, but cannot independently prove it. Conflicting answers remain unresolved. Reconfirm the end-of-effective-day position before filing. Keep actual client material in approved private matter storage, never this public repository.

Each JSON fact uses `{"value": ..., "evidence": ["D1, page 2, paragraph 3"]}`. Empty evidence, missing values and invalid types block a regime. References only demonstrate provenance has been recorded. The tool does not inspect those documents or determine their authenticity, weight, completeness or legal sufficiency. Record these in the solicitor review below. Do not insert dummy references to clear a gate.

`examples/sdlt-joint-synthetic.json` is a runnable synthetic example and the input contract. `worldwide_interests` must list all OTHER residential interests, including interests disposed of during the effective day marked not held at day end. Include jointly owned shares, gifts, inheritances, overseas interests, life/income/occupation rights and minor-child attribution. Do not omit an interest because it might qualify for an exception. Record underlying address/title/country, acquisition basis, share, value, original lease term and reversionary lease evidence in the questionnaire and evidence. `share_market_value_gbp` is the value of the person's interest, not necessarily the entire property's value. Disregarding an alleged non-major interest requires source-backed analysis, not a client label.

## Determine eligibility before arithmetic

1. Establish effective date (including substantial performance where relevant), consideration including debt assumed, jurisdiction and scope. Positively confirm `special_factors: []` only after the questionnaire and documents establish none apply. A company, trust, minor, mixed use, linked transaction, relief/exemption, multiple dwellings, existing-share increase, spouse transfer, lease rent, uncertain major-interest status, inheritance exception, divorce order, unusual financing or transition goes to specialist review. Do not use ordinary bands as a workaround.
2. For each purchaser test Schedule 4ZA paragraph 3 conditions A-D: transaction consideration at least £40,000; purchased interest not reversionary on a lease exceeding 21 years; a qualifying OTHER dwelling interest worth at least £40,000 held at day end; and no qualifying replacement main residence. The size of the share acquired does not dilute the whole-transaction test.
3. For `replacement: completed`, document intention to occupy the new main home, a disposal in the preceding three-year window, occupation of the old home as main residence within that window, complete disposal by purchaser and relevant spouse, and no intervening main-home acquisition. `disposal_date` must be the disposal effective date. The boolean conditions summarise lawyer-reviewed evidence, not factual presumptions. Same-day disposal may qualify. More complex replacements and exceptional timing require advice.
4. For `replacement: sale_pending`, higher rates remain potentially due now. Do not deduct an anticipated refund. Reassess all purchasers and relevant spouses after disposal. Someone else continuing to satisfy A-D can prevent a refund for the transaction.
5. For every purchaser record `spouse_status`: `none`, `living_together`, or `permanently_separated`. Legal separation means the applicable statutory test, not living at different addresses for work. For `living_together` supply a full `spouse` profile, even if also a named purchaser. It is tested hypothetically under paragraph 9. Reconcile duplicate profiles against the same evidence. The attributed spouse does not recursively introduce another spouse and is not treated as an actual purchaser for residence testing.
6. A nominee with absolutely no beneficial interest may be excluded under SDLTM09764 only with written evidence, and the spouse exception must be considered. Rights to income, occupation or capital proceeds defeat a simple no-benefit assertion. The current automated route refers this to specialist review rather than excluding a named purchaser.
7. Determine Sch 9A residence separately for every actual purchaser. Nationality, visa and ordinary income-tax residence are insufficient. Ordinary individual route: record presence at the end of at least 183 days in the 365-day period ending on the effective date, with travel/presence evidence and `uk_days_in_365_ending_effective_date`. Nonresidence, Crown employment, a special residence rule or spouse deeming is a specialist path. A resident spouse can deem the other resident only where jointly buying, living together and neither acting as settlement trustee. An absent spouse is not automatically a residence purchaser. The 2% surcharge is separate from additional-dwelling rates and can combine with them. This candidate does not compute nonresident tax.
8. Any unresolved issue means `regime: null`, no calculation. A known higher-rate trigger is retained even when another issue prevents final selection. Fully evidenced supported facts return `ready_for_solicitor_review`, never approved. Then the separate arithmetic function applies the selected regime to the whole consideration, with dated-source warnings.

## Exceptions and refunds

Schedule 4ZA paragraph 16 can disregard a jointly inherited interest not exceeding 50% for three years, subject to the statutory combined-spouse/share rules and later increases. Obtain probate/inheritance dates, beneficial entitlements and subsequent changes; refer for specialist assessment. Paragraphs 7A (further interests), 9A (spousal transfers), 9B (property adjustment), and 10-15 (trusts/children etc.) also need evidence and advice. No exception is automatically granted.

For higher-rate refund review obtain purchase/return UTR, effective and statutory filing dates, tax paid, old-home occupation and disposal documents, retained-interest checks for purchaser/spouse, all joint profiles and bank details through approved firm channels. Normally dispose within three years and claim by the later of 12 months after disposal or the statutory filing date. An actual late filing is not a substitute for the statutory filing date. Exceptional circumstances applications need separate advice; routine chain delays are not automatically exceptional. Do not promise a refund until the whole transaction is retested.

For a separate nonresident surcharge refund, each actual individual purchaser must satisfy Sch 9A's qualifying residence rule (subject to relevant spouse provisions): 183 days in a continuous 365-day period within the two-year period starting 364 days before and ending 365 days after the effective date. Qualifying periods may differ between purchasers. An amendment must normally be made within two years of the effective date. Diarise actual dates only after confirming trigger dates and current legislation. Neither refund route is automatically approved by this tool.

## Running and solicitor review

```
PYTHONPATH=src python -m conveyancing_skill.cli sdlt-assess /approved/private/input.json
PYTHONPATH=src python -m conveyancing_skill.sdlt /approved/private/input.json
```

The module command returns exit 2 for unresolved eligibility. The general CLI returns JSON with the explicit status; its existing exit convention is retained. The old `tax-estimate` API/CLI remains an arithmetic-only illustration for compatibility. Its manually selected flag never establishes eligibility and must not be used for joint-purchaser conclusions.

Review record: matter reference; jurisdiction; scope; role; document inventory and locators; each purchaser/spouse's A-D findings; beneficial ownership/exclusions; residence basis; competing evidence; proposed regime; rate effective dates and transitions; band computation; separate surcharge/relief review; refund contingencies and deadlines; enquiries/owner/deadline; reviewer/name/date/decision. Leave the decision pending until an authorised practitioner decides. Never infer readiness to exchange, pay tax, file or complete from this assessment.

## Synthetic £300,000 explanation for review

A has documented a completed qualifying replacement. B retains a qualifying £90,000 interest in another dwelling and is not replacing a main home. Both are ordinary SDLT UK residents, with no relevant spouses or special factors. B meets conditions A-D, so the entire £300,000 uses higher rates under paragraph 2(3), not just B's percentage.

| Portion | Rate | Duty |
|---|---:|---:|
| First £125,000 | 5% | £6,250 |
| Next £125,000 | 7% | £8,750 |
| Remaining £50,000 | 10% | £5,000 |
| Total | | £20,000 |

If all purchasers and relevant spouses instead fail to trigger higher rates, the ordinary no-relief calculation is £0 + £2,500 + £2,500 = £5,000. These examples assume the stated supported facts. The difference is £15,000; it is not a promised refund. No professional approval, submission or payment is implied.
