# Formalisation bridge
The authoritative legal records stay in knowledge/legislation/rules.json and source-index.json. The candidate map stores exact baseline records, not a competing legal knowledge base. Inventory detects additions, removals and edits and hashes the wider knowledge and core trees. It never declares legal validity. GitHub Actions runs inventory when the knowledge or formal directories change. A changed candidate is stale until reviewed; a new rule is explicitly not formalised.

The current deterministic generator is the inventory report: it produces a structured queue for future formalisation, not executable translations of arbitrary prose. AI-assisted translation, candidate Lean code generation and PR automation are follow-on features; do not enable an automatic legal approval or automatic code execution of untrusted generated text.

Verification accepts only explicit required-title IDs and statuses, rejecting duplicate, empty or incomplete title sets. All inputs are supplied assumptions, not authenticated evidence. The Python oracle is intentionally simple and independent of the Lean executable. Both implement the generic model, not every current legal or lender rule. Runtime agreement is not proof of input truth or legal interpretation. No plugin integration is active. Only run a locally built trusted binary. Use fictional identifiers in public tests. Do not upload client inputs or verification reports to a public repository.

Inventory: python formal-bridge/leanconvey_bridge.py inventory
Strict mapped-drift check: python formal-bridge/leanconvey_bridge.py inventory --fail-on-drift
Verify: python formal-bridge/leanconvey_bridge.py verify formal-bridge/examples/two-titles.json
