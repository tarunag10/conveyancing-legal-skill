"""Check named kernel theorem dependencies; reject missing or unexpected results."""
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[1]
declared = set()
for path in (root / "formal/LeanConvey").glob("*.lean"):
    declared.update("LeanConvey." + name for name in re.findall(r"^theorem\s+(\w+)", path.read_text(), re.M))
expected = set(re.findall(r"^#print axioms (\S+)", (root / "formal/Audit.lean").read_text(), re.M))
if not declared or declared != expected:
    raise SystemExit("Theorem audit list is incomplete")
allowed = {"propext", "Classical.choice", "Quot.sound"}
observed = {}
for match in re.finditer(r"'([^']+)'\s+(?:does not depend on any axioms|depends on axioms:\s*\[([^\]]*)\])", Path(sys.argv[1]).read_text()):
    name, dependencies = match.groups()
    if name in observed:
        raise SystemExit("Duplicate audit result")
    observed[name] = {item.strip() for item in (dependencies or "").split(",") if item.strip()}
if set(observed) != expected:
    raise SystemExit("Missing or unexpected theorem audit output")
for name, dependencies in observed.items():
    if dependencies - allowed:
        raise SystemExit(f"Disallowed kernel dependencies in {name}: {dependencies - allowed}")
print(f"Kernel dependency audit passed for {len(observed)} named theorems")
