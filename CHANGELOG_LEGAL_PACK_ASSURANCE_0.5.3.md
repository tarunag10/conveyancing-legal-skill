# v0.5.3 - pre-delivery audit enforcement (2026-12-01)

- Added the standard-library `conveyancing_skill.pack_assurance` executable module and `conveyancing-pack-audit` CLI entry point.
- Enforces evidence-linked document register, actual page coverage, visual page checks, duplicate matching-hash evidence, missing-instrument flags, material issue crosswalk to email or referenced schedule, complete auction contract topic matrix, and business-day arithmetic against supplied holidays, and optional exact-decimal financial reconciliation.
- Added JSON record field guide, private-storage documentation and synthetic negative/positive regression tests.
- Added mandatory validation execution/fallback instructions to the existing legal-pack-assurance skill, references and final report checklist.
- Aligned package/plugin version metadata to 0.5.3. Existing legal modules, original templates, branding, ownership and private audience retained.
- Important: machine validation is **only structural and arithmetic**. It cannot inspect original client documents on its own or approve legal advice.
