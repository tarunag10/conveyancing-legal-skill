"""Copy canonical workflow registries into a new directory without overwriting reviews."""
import argparse
from pathlib import Path
from shutil import copyfile

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "knowledge" / "workflows"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path, help="New directory for a seed copy")
    args = parser.parse_args()
    target = args.output_dir.resolve()
    if target == CANONICAL or ROOT in target.parents:
        parser.error("The seed destination must be outside the source checkout")
    target.mkdir(mode=0o700)
    for name in ("stages.json", "profiles.json"):
        copyfile(CANONICAL / name, target / name)
    print(f"Canonical workflow seeds copied to {target}")


if __name__ == "__main__":
    main()
