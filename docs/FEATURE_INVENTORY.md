# Feature inventory and deployment status

| Feature | Implemented | Verified / readiness |
|---|---|---|
| Canonical portable skill instructions | Yes | Filesystem review; live platform import not tested |
| Claude Code, Codex, Cursor, Gemini CLI folder adapters | Yes | Installed directories and short launchers; host discovery not tested |
| ChatGPT Projects fallback | Yes | Copy-ready instructions; manual upload required |
| ChatGPT desktop plugin package | Yes; repo marketplace configured and local CLI reports installed/enabled | ChatGPT UI visibility, workspace publication and public directory listing have not been verified |
| 15 end-to-end conveyancing stages | Yes | Stage-specific expected deliverables plus fillable evidence, findings, action, client/lender and human-review records; all start outstanding |
| 39 matter-specific profiles | Yes | Detailed variation tasks; workflow approval remains manual |
| All 15 property categories, including separate equity release/remortgage | Yes (specialist skill, playbook and original worksheet) | Current law, forms, lender and matter-specific approvals remain subject to point-of-use checks |
| Registered/unregistered title, deeds, charges, access | Yes (reference and risk triage) | No automatic title opinion or visually verified plan interpretation |
| Auction, buy-to-let, bridging, corporate borrowers, ILA | Yes (reference and checklist) | No lender-specific Part 2 content, approved security package or lawyer certification |
| Leasehold, building safety, commercial, VAT/TOGC | Yes (reference) | Specialist provisions require matter-specific review |
| Forms library (100 entries) | Yes (index) | TR1 Word and PDF hashes checked on 28 November 2026; other binary revisions and panel coverage remain selective |
| Dated source registry (83) | Yes | General source-check baseline 27 Oct 2026, later checks separately dated; 63 rule records indexed, legal sign-off remains outstanding |
| Buyer-side completion money reconciliation | Yes, executable | Input-only; actual client account/lender evidence not confirmed |
| Narrow basic residential SDLT/LTT calculator | Yes, executable | Illustrative bands with freshness warnings; complex cases refused |
| Selected statutory days / OS priority date | Yes, executable | Holiday list required; contractual notice analysis manual |
| PDF/Word evidence text extraction | Yes, optional dependencies | Text extraction and explicit bounded local OCR are available; OCR needs separate dependencies and visual signature or plan checks remain manual |
| Editable original Word and replacement change logs | Yes, optional dependency | Only literal same-run placeholders; no protected form mutation or guaranteed preservation of layout |
| Content change watcher | Yes, opt-in | Domain allowlist and SHA256; no actual law effect determination |
| GitHub Actions CI / periodic watch definitions | Yes | GitHub repository has CI and scheduled source-watch definitions; ChatGPT does not execute them |
| Test scenarios | Yes | Fictional stress tests in `tests/fixtures` with Python unit tests |
| Full DMS, access control, authenticated user actions | No | Integrate only after firm security design and approval |
| Automatic exchange, payment, filing and third-party communications | Intentionally no | Requires explicit professional authorisation plus tool permissions |

### Most important gaps before a true production deployment

1. Form binary validation and precise per-form panel, execution and version details; licensed form source access.
2. Exhaustive legal sign-off for operative, transitional and jurisdictional status; live lender conditions.
3. Adversarial document parsing and OCR validation, scanned plans and boundary interpretation.
4. Independent legal and QA review, platform-by-platform acceptance, secure file storage and live CI deployment.

## Development additions in 0.1.5

All 15 stages now have stage-specific review prompts and escalation triggers. The document matrix, combined matter review record, source review record and priority forms navigation support supervised work; they are blank aids, not validated form binaries, legal sign-off, live integrations, secure storage or production certification. The source/form links are point-in-time pointers and require rechecking.
