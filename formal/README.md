# LeanConvey 0.1.0 (experimental)
Independent formal verification project; existing Conveyancing Legal Skill remains the default. This directory is not a legal opinion, source validation or approval service. Lean 4 v4.19.0 is a deliberately pinned baseline, not a claim to be the latest version. No Mathlib dependency yet.

## Run
Install elan from https://lean-lang.org/install/ and from this directory run lake build. The Lean library contains theorem declarations and compile-time regression examples. Run the executable with: lake exe leanconvey check confirmed confirmed confirmed confirmed confirmed missing
Expected result: blocked. The first four arguments are priority, insurance, redemption and other lender conditions; remaining arguments are evidence statuses for required titles. Direct CLI calls assume the complete title list is already established. Use the Python bridge for strict input validation and independent comparison.

From the repository root run:
- python formal-bridge/leanconvey_bridge.py inventory
- python formal-bridge/leanconvey_bridge.py verify formal-bridge/examples/two-titles.json
- python -m unittest discover -s formal-bridge/tests -v

Verification uses the built executable at formal/.lake/build/bin/leanconvey. The executable is fixed to this checkout; custom binary paths are not accepted. Missing runtime, invalid input and mismatch never yield a verified result. All outputs retain human_review_required.

Read the [implementation plan](../docs/LEANCONVEY_PLAN.md), [governance](../docs/LEANCONVEY_GOVERNANCE.md), [integration contract](../docs/LEANCONVEY_INTEGRATION.md) and [bridge documentation](../formal-bridge/README.md). No private client information in Git, CI logs or public issues.

The bridge sends validated statuses via stdin to a fixed command in the trusted checkout (POSIX/Linux/macOS). Use `python formal-bridge/leanconvey_bridge.py validate INPUT.json` to validate without Lean; `schema-for-titles TITLES.json` produces a specialised JSON Schema from an independently established JSON array of title IDs.
