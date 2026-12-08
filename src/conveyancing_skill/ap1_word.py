"""Populate a review copy derived from the known HMLR Word binary."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from .ap1 import CHECK_FIELDS, TEXT_FIELDS, WORD_SHA256


def _convert(source, target, profile, kind):
    try:
        subprocess.run(
            ["soffice", f"-env:UserInstallation={profile.as_uri()}", "--headless",
             "--convert-to", kind, "--outdir", str(target), str(source)],
            check=True, capture_output=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("LibreOffice conversion failed") from exc
    path = target / f"{source.stem}.{kind}"
    if not path.is_file():
        raise ValueError("LibreOffice did not produce the expected document")
    return path


def _positions(pdf):
    try:
        completed = subprocess.run(
            ["pdftotext", "-bbox", str(pdf), "-"], check=True, capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Poppler PDF layout check failed") from exc
    root = ElementTree.fromstring(completed.stdout)
    return [
        Counter((word.text, round(float(word.attrib["xMin"]), 1),
                 round(float(word.attrib["yMin"]), 1)) for word in page.findall("{*}word"))
        for page in root.iterfind(".//{*}page")
    ]


def _target(field):
    if field in TEXT_FIELDS:
        return TEXT_FIELDS[field]
    application = re.fullmatch(r"4\.application\.([1-4])\.(wording|value|fee)", field)
    if application:
        column = {"wording": 3, "value": 4, "fee": 7}[application[2]]
        return 6 + int(application[1]), column, 0, ""
    document = re.fullmatch(r"5\.document\.([1-9])", field)
    if document:
        row, column = divmod(int(document[1]) - 1, 3)
        return 16 + row, (3, 5, 9)[column], 0, ""
    raise ValueError(f"No Word mapping for {field}")


def _fill(doc, fields):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    table = doc.tables[1]
    additions = Counter()
    selected = []
    for field, record in fields.items():
        if record["status"] != "draft_value":
            continue
        value = record["value"]
        if field in CHECK_FIELDS:
            name = CHECK_FIELDS[field][value]
            matches = doc.element.xpath(f".//w:ffData[w:name/@w:val='{name}']/w:checkBox")
            if len(matches) != 1 or matches[0].find(qn("w:checked")) is not None:
                raise ValueError(f"Unexpected checkbox structure for {field}")
            checked = OxmlElement("w:checked")
            checked.set(qn("w:val"), "1")
            matches[0].append(checked)
            selected.append(name)
        else:
            row, col, index, prefix = _target(field)
            paragraph = table.rows[row].cells[col].paragraphs[index]
            if paragraph.text.strip() != prefix:
                raise ValueError(f"Unexpected form structure for {field}")
            paragraph.add_run((" " if prefix else "") + value)
            additions.update(value.split())
        record["status"] = "populated"
    return additions, selected


def populate_word(source, output, result):
    """Publish only after the official source and rendered review copy pass checks."""
    try:
        from docx import Document
    except ImportError as exc:
        raise ValueError("Install the documents extra to populate the Word review copy") from exc

    source = source.resolve(strict=True)
    output = output.resolve()
    word_path = output.with_name(f"{output.stem}-review.docx")
    if output == word_path or output.exists() or word_path.exists():
        raise ValueError("Choose a new evidence log and Word output name")
    original = source.read_bytes()
    if hashlib.sha256(original).hexdigest() != WORD_SHA256:
        raise ValueError("The Word binary differs from the verified AP1 revision; refresh the form mapping")

    with TemporaryDirectory(prefix=".ap1-", dir=output.parent) as scratch:
        private = Path(scratch)
        profile = private / "profile"
        official = private / "official.doc"
        official.write_bytes(original)
        base = _convert(official, private, profile, "docx")
        baseline = _positions(_convert(base, private, profile, "pdf"))
        doc = Document(base)
        additions, checks = _fill(doc, result["fields"])
        draft = private / "draft.docx"
        doc.save(draft)
        rendered = _positions(_convert(draft, private, profile, "pdf"))
        if len(baseline) != 7 or len(rendered) != len(baseline) or any(
            before - after for before, after in zip(baseline, rendered)
        ):
            raise ValueError("Rendered prescribed text moved; use manual completion or continuation sheet")
        extra = Counter()
        for before, after in zip(baseline, rendered):
            for (word, _, _), count in (after - before).items():
                extra[word] += count
        if additions - extra:
            raise ValueError("Some inserted text was not rendered in full; complete manually")
        check_doc = Document(draft)
        for name in checks:
            if not check_doc.element.xpath(f".//w:ffData[w:name/@w:val='{name}']//w:checked[@w:val='1']"):
                raise ValueError("A selected checkbox was not retained")
        result["word_review"] = {
            "file": word_path.name,
            "source_sha256": WORD_SHA256,
            "render_check": "Seven pages; prescribed text and positions retained against the converted blank.",
            "status": "Converted from the official .doc for review. Verify visually before any use.",
        }
        # Reserve both output names exclusively and remove the new log if the second write fails.
        with output.open("x", encoding="utf-8") as handle:
            try:
                json.dump(result, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                with word_path.open("xb") as word_handle:
                    try:
                        word_handle.write(draft.read_bytes())
                    except OSError:
                        word_path.unlink()
                        raise
            except (OSError, ValueError):
                output.unlink()
                raise
