"""Create a supervised field-level evidence log for common HMLR forms."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import re

from .engine import load
from .hmlr_word import populate_word, tr1_word as tr1_word

# These panels contain prescribed wording, operative dates, or human declarations.
RESERVED = {
    "TR1": {3, 7, 12}, "TP1": {4, 8, 13}, "CH1": {3, 10}, "DS1": {3, 6, 8},
    "OS1": {10}, "OS2": {10}, "FR1": {12, 13, 14, 15, 16, 17}, "AS1": {3, 8, 12},
}


def prepare(record):
    code = record["form"]
    manifests = load("knowledge/forms/COMMON_HMLR_SOURCES.json")
    source = manifests.get(code)
    if source is None:
        raise ValueError("Unsupported HMLR form")
    evidence = record.get("evidence", {})
    rows = record.get("fields", {})
    fields = {}
    for key, entry in rows.items():
        if not re.fullmatch(r"[1-9][0-9]*\.[a-z][a-z0-9_]*", key):
            raise ValueError(f"Invalid field ID: {key}")
        panel = int(key.split(".")[0])
        if panel > source["panels"]:
            raise ValueError(f"{code} has no panel {panel}")
        value = entry.get("value")
        if value is not None and not isinstance(value, str):
            raise ValueError(f"{key}: expected a text value or null")
        refs = entry.get("evidence", [])
        if not isinstance(refs, list) or not all(isinstance(ref, str) for ref in refs):
            raise ValueError(f"{key}: expected a list of evidence IDs")
        if panel in RESERVED[code]:
            status = "reserved"
        elif not value or not value.strip():
            status = "blank"
        elif refs and all(evidence.get(ref, {}).get("status") == "reviewed"
                          and evidence[ref].get("document") and evidence[ref].get("locator")
                          for ref in refs):
            status = "draft_value"
        else:
            status = "unsupported"
        fields[key] = {"status": status, "value": value if status == "draft_value" else None,
                       "evidence": refs}
    for panel in range(1, source["panels"] + 1):
        if not any(key.startswith(f"{panel}.") for key in fields):
            fields[f"{panel}.review"] = {"status": "reserved" if panel in RESERVED[code] else "blank",
                                         "value": None, "evidence": []}
    return {
        "form": code, "reference_revision": source["revision"],
        "status": "DRAFT — SUPERVISING SOLICITOR APPROVAL REQUIRED",
        "fields": dict(sorted(fields.items(), key=lambda item: int(item[0].split(".")[0]))),
        "evidence": evidence,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="New review log path")
    templates = parser.add_mutually_exclusive_group()
    templates.add_argument("--official-word", type=Path, help="Optional hash-verified official Word original")
    templates.add_argument("--official-tr1", type=Path, help="Legacy spelling for a TR1 Word original")
    args = parser.parse_args()
    try:
        record = json.loads(args.input.read_text(encoding="utf-8"))
        result = prepare(record)
        output = args.output.resolve()
        if record.get("synthetic") is not True and any((path / ".git").exists() for path in output.parents):
            raise ValueError("Use approved private matter storage outside the Git checkout")
        review = output.with_name(f"{output.stem}-review.docx")
        document = None
        source = args.official_word or args.official_tr1
        if args.official_tr1 and result["form"] != "TR1":
            raise ValueError("--official-tr1 requires a TR1 evidence record")
        if source:
            if output.exists() or review.exists():
                raise ValueError("Choose a new log and Word review path")
            with TemporaryDirectory(prefix=".hmlr-form-", dir=output.parent) as scratch:
                document = populate_word(source, result, Path(scratch))
        with output.open("x", encoding="utf-8") as file:
            try:
                json.dump(result, file, indent=2, ensure_ascii=False)
                file.write("\n")
                if document is not None:
                    with review.open("xb") as word:
                        try:
                            word.write(document)
                        except OSError:
                            review.unlink()
                            raise
            except (OSError, ValueError):
                output.unlink()
                raise
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
        parser.exit(2, f"Form review log failed: {exc}\n")


if __name__ == "__main__":
    main()
