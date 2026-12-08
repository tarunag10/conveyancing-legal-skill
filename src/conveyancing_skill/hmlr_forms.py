"""Create a supervised field-level evidence log for common HMLR forms."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import re

from .ap1_word import _convert, _positions
from .engine import load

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


# Stable blank paragraphs in the hash-verified TR1, after LibreOffice import.
TR1_WORD_TARGETS = {
    "1.title_number": (0, 2, "Title number(s) of the property:"),
    "2.property": (0, 3, "Property:"),
    "4.transferor": (0, 5, "Transferor:"),
    "5.transferee": (1, 0, "Transferee for entry in the register:"),
}


def tr1_word(source, result, folder):
    """Build the safely mapped subset of a TR1 on the genuine Word original."""
    try:
        from docx import Document
    except ImportError as exc:
        raise ValueError("Install the documents extra for the Word review copy") from exc
    if result["form"] != "TR1":
        raise ValueError("Automated Word preparation is currently mapped for TR1 only")
    data = source.read_bytes()
    expected = load("knowledge/forms/COMMON_HMLR_SOURCES.json")["TR1"]["word"]["sha256"]
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("TR1 Word binary differs from the verified source")
    profile = folder / "profile"
    original = folder / "official.doc"
    original.write_bytes(data)
    blank = _convert(original, folder, profile, "docx")
    before = _positions(_convert(blank, folder, profile, "pdf"))
    document = Document(blank)
    inserted = []
    for field, (table, row, label) in TR1_WORD_TARGETS.items():
        entry = result["fields"].get(field, {})
        if entry.get("status") != "draft_value":
            continue
        value = entry["value"]
        if any(ord(ch) < 32 for ch in value):
            raise ValueError(f"{field}: use one line of plain text")
        paragraphs = document.tables[table].rows[row].cells[2].paragraphs
        if paragraphs[0].text.strip() != label or paragraphs[1].text.strip():
            raise ValueError(f"{field}: unexpected form structure")
        paragraphs[1].add_run(value)
        inserted.append(field)
    draft = folder / "draft.docx"
    document.save(draft)
    after = _positions(_convert(draft, folder, profile, "pdf"))
    if len(before) != 4 or len(after) != len(before) or any(a - b for a, b in zip(before, after)):
        raise ValueError("TR1 layout check failed. Use the evidence log and complete the form manually")
    rendered = Counter()
    for a, b in zip(before, after):
        for (word, _, _), count in (b - a).items():
            rendered[word] += count
    requested = Counter(word for field in inserted for word in result["fields"][field]["value"].split())
    if requested - rendered:
        raise ValueError("Some TR1 text did not render in full")
    for field in inserted:
        result["fields"][field]["status"] = "populated"
    result["word_review"] = "Review copy generated from the verified TR1 .doc. Human visual comparison required."
    return draft.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="New review log path")
    parser.add_argument("--official-tr1", type=Path, help="Optional hash-verified TR1 Word original")
    args = parser.parse_args()
    try:
        record = json.loads(args.input.read_text(encoding="utf-8"))
        result = prepare(record)
        output = args.output.resolve()
        if record.get("synthetic") is not True and any((path / ".git").exists() for path in output.parents):
            raise ValueError("Use approved private matter storage outside the Git checkout")
        review = output.with_name(f"{output.stem}-review.docx")
        document = None
        if args.official_tr1:
            if output.exists() or review.exists():
                raise ValueError("Choose a new log and Word review path")
            with TemporaryDirectory(prefix=".tr1-", dir=output.parent) as scratch:
                document = tr1_word(args.official_tr1, result, Path(scratch))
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
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        parser.exit(2, f"Form review log failed: {exc}\n")


if __name__ == "__main__":
    main()
