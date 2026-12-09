"""Render evidence-linked buyer enquiries as local, supervised Word drafts."""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import re
import string as characters

from .enquiry_output import private_revision

GROUPS = (
    "Contract and auction", "Title and plan", "Charges and restrictions",
    "Searches and property information", "Lease and management",
    "Occupation and commercial", "Completion and registration", "Finance and tax",
)
KINDS = {
    "missing_document", "substantive_defect", "discrepancy",
    "further_investigation", "answered",
}
COVERAGE = {"reviewed", "outstanding", "not_applicable"}
DOCUMENT_STATUS = {"reviewed", "partial", "unreadable", "unassessed", "superseded"}


def string(record, key, optional=False):
    value = record.get(key, "" if optional else None)
    if not isinstance(value, str) or (not optional and not value.strip()):
        raise ValueError(f"{key} must be {'a' if optional else 'a non-empty'} text field")
    value = value.strip()
    if key in record:
        record[key] = value
    return value


def records(record, key):
    value = record.get(key)
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError(f"{key} must be a list of objects")
    return value


def indexed(items, pattern=r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}"):
    result = {}
    for item in items:
        identifier = string(item, "id")
        if not re.fullmatch(pattern, identifier) or identifier in result:
            raise ValueError("Invalid or duplicate record ID")
        result[identifier] = item
    return result


def validate(data):
    return _validate(deepcopy(data))


def _validate(data):
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Expected input schema_version 1")
    matter = data.get("matter")
    if not isinstance(matter, dict):
        raise ValueError("matter must be an object")
    for field in ("reference", "property", "jurisdiction", "tenure", "use", "route", "stage"):
        string(matter, field)
    for field in ("buyer", "seller", "reviewer"):
        string(matter, field, optional=True)
    choices = {
        "jurisdiction": {"England", "Wales"},
        "tenure": {"freehold", "leasehold", "mixed", "unconfirmed"},
        "use": {"residential", "commercial", "mixed", "unconfirmed"},
        "route": {"private_treaty", "auction"},
        "stage": {"pre_exchange", "pre_bid", "exchanged", "unconfirmed"},
    }
    for field, allowed in choices.items():
        if matter[field] not in allowed:
            raise ValueError(f"Invalid {field}")
    if matter["stage"] == "pre_bid" and matter["route"] != "auction":
        raise ValueError("Pre-bid stage requires an auction")
    if matter["stage"] == "pre_exchange" and matter["route"] == "auction":
        raise ValueError("Use pre_bid, exchanged or unconfirmed for an auction")
    for field in ("titles", "roles"):
        values = matter.get(field)
        if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError(f"{field} must be a list of non-empty strings")
        matter[field] = [value.strip() for value in values]
    if "buyer" not in matter["roles"]:
        raise ValueError("This module requires a buyer-side role")

    date.fromisoformat(string(matter, "draft_date"))
    documents = indexed(records(data, "documents"), r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
    for document in documents.values():
        string(document, "name")
        string(document, "version")
        if string(document, "visibility") not in ("seller_shared", "internal"):
            raise ValueError("Invalid source visibility")
        if string(document, "status") not in DOCUMENT_STATUS:
            raise ValueError("Invalid document review status")
    coverage = records(data, "coverage")
    topics = [string(item, "subject") for item in coverage]
    if len(topics) != len(GROUPS) or set(topics) != set(GROUPS):
        raise ValueError("Coverage must contain each subject once")
    for item in coverage:
        if string(item, "status") not in COVERAGE:
            raise ValueError("Invalid coverage status")
        string(item, "note")

    issues = indexed(records(data, "issues"))
    external_keys = set()
    for issue in issues.values():
        kind = string(issue, "kind")
        question = string(issue, "question", optional=True)
        if kind not in KINDS or string(issue, "subject") not in GROUPS:
            raise ValueError("Invalid issue classification or subject")
        for field in ("summary", "next_action", "owner", "deadline", "constraint_check"):
            string(issue, field, optional=field in {"owner", "deadline", "constraint_check"})
        if issue.get("deadline"):
            date.fromisoformat(issue["deadline"])
        risk = string(issue, "risk", optional=True)
        allowed_risks = {"R0", "R1", "R2", "R3", "R4"}
        classifications = records(issue, "risk_classifications") if "risk_classifications" in issue else [
            {"level": risk, "next_action": issue["next_action"]}
        ]
        levels = set()
        for classification in classifications:
            level = string(classification, "level")
            if level not in allowed_risks or level in levels:
                raise ValueError("Invalid or duplicate risk level")
            levels.add(level)
            string(classification, "next_action")
        if not levels or (risk and risk not in levels):
            raise ValueError("Provide risk classifications consistent with any legacy risk field")
        issue["risk_classifications"] = classifications
        if string(issue, "recipient") not in ("seller_solicitor", "internal"):
            raise ValueError("Invalid recipient")
        if kind == "missing_document":
            string(issue, "missing_document")
        references = records(issue, "sources")
        has_shareable_anchor = False
        for source in references:
            doc = documents.get(string(source, "document_id"))
            if doc is None:
                raise ValueError("Unknown document ID in issue reference")
            string(source, "locator")
            string(source, "fact")
            if string(source, "weight") not in ("E0", "E1", "E2", "E3"):
                raise ValueError("Invalid evidence weight")
            share_label = string(source, "external_locator", optional=True)
            if share_label:
                if doc["visibility"] != "seller_shared" or doc["status"] != "reviewed":
                    raise ValueError("External locator requires a reviewed, seller-shared source")
                if source["weight"] == "E0":
                    raise ValueError("Unreadable or missing evidence cannot anchor an external locator")
                has_shareable_anchor = True
        if kind == "answered" and not references:
            raise ValueError("Answered items require supporting evidence")
        if issue["recipient"] == "seller_solicitor" and kind != "answered":
            if not question or not has_shareable_anchor:
                raise ValueError("Seller enquiries require wording and a reviewed, shareable source reference")
            if matter["route"] == "auction" or matter["stage"] in ("exchanged", "unconfirmed"):
                string(issue, "constraint_check")
            key = " ".join(re.findall(r"\w+", question.casefold()))
            if not key or key in external_keys:
                raise ValueError("Duplicate or empty seller enquiry")
            external_keys.add(key)
    return matter, documents, issues


def add_page_number(paragraph, qn, OxmlElement):
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    paragraph._p.append(field)


def write_word(path, matter, external, numbers):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt, RGBColor

    doc = Document()
    doc.core_properties.title = "Enquiries Raised"
    doc.core_properties.author = ""
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(18)
    section.top_margin = section.bottom_margin = Mm(18)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(11)
    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header.add_run("DRAFT FOR SUPERVISING SOLICITOR REVIEW").bold = True
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_page_number(footer, qn, OxmlElement)
    heading = doc.add_heading("ENQUIRIES RAISED", level=0)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph(matter["property"]).runs[0].bold = True
    particulars = [("Title", ", ".join(matter["titles"])),
                   ("Buyer", matter.get("buyer")), ("Seller", matter.get("seller")),
                   ("Our reference", matter["reference"])]
    for label, value in particulars:
        if value:
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.space_after = Pt(2)
            paragraph.add_run(f"{label}: ").bold = True
            paragraph.add_run(value)
    if not external:
        doc.add_paragraph("No seller enquiries identified in this draft.")
        doc.save(path)
        return

    draft_date = date.fromisoformat(matter["draft_date"])
    for subject in GROUPS:
        enquiries = [issue for issue in external if issue["subject"] == subject]
        if not enquiries:
            continue
        heading = doc.add_heading(subject, level=2)
        heading.paragraph_format.keep_with_next = True
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        table.autofit = False
        widths = (91, 29, 29, 25)
        for column, width in zip(table.columns, widths):
            column.width = Mm(width)
        labels = ("Date & Enquiry", "Response & Date", "Further Action", "Response")
        header_row = table.rows[0]
        header_row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for cell, width, label in zip(header_row.cells, widths, labels):
            cell.width = Mm(width)
            run = cell.paragraphs[0].add_run(label)
            run.bold = True
            run.font.color.rgb = RGBColor.from_string("FFFFFF")
            shading = OxmlElement("w:shd")
            shading.set(qn("w:fill"), "263B50")
            cell._tc.get_or_add_tcPr().append(shading)
            cell.paragraphs[0].paragraph_format.keep_with_next = True
        for issue in enquiries:
            row = table.add_row()
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            for cell, width in zip(row.cells, widths):
                cell.width = Mm(width)
            paragraph = row.cells[0].paragraphs[0]
            paragraph.add_run(f'{numbers[issue["id"]]}. ').bold = True
            paragraph.add_run(issue["question"])
            labels = dict.fromkeys(s["external_locator"] for s in issue["sources"] if s.get("external_locator"))
            source = row.cells[0].add_paragraph(" / ".join(labels))
            source.runs[0].italic = True
            source.runs[0].font.size = Pt(9)
            if issue is enquiries[0]:
                row.cells[0].add_paragraph(f"{draft_date.day} {draft_date:%B %Y}")
    doc.save(path)


def _md(value):
    # Numeric references are rendered as inert text rather than Markdown
    # syntax or raw HTML. Normalise newlines so data cannot begin new blocks.
    cleaned = " ".join(value.split())
    return "".join(f"&#{ord(char)};" if char in characters.punctuation else char for char in cleaned)


def write_schedule(file, matter, coverage, documents, issues, numbers):
    lines = ["# Internal evidence schedule", "", "**Private | Supervising solicitor review pending**", "",
             _md(matter["reference"]), _md(matter["property"]), "",
             f'{matter["jurisdiction"]} | {matter["tenure"]} | {matter["use"]} | '
             f'{matter["route"]} | {matter["stage"]}',
             f'Reviewer: {_md(matter.get("reviewer") or "To be assigned")}', "",
             "## Purchase-pack coverage", ""]
    lines.extend(f'- **{r["subject"]}** ({r["status"]}) — {_md(r["note"])}' for r in coverage)
    lines += ["", "## Document inventory", ""]
    lines.extend(f'- {_md(doc["id"])} · {_md(doc["name"])} · {_md(doc["version"])} · {doc["status"]} · '
                 f'{doc["visibility"]}' for doc in documents.values())
    lines += ["", "## Issue and evidence records"]
    for identifier, issue in issues.items():
        number = f"Enquiry {numbers[identifier]}" if identifier in numbers else "Internal record"
        lines += ["", f"### {_md(identifier)} | {number}", "", _md(issue["summary"]), "",
                  f'- Subject and classification: {_md(issue["subject"])} / {_md(issue["kind"])}',
                  f'- Next action: {_md(issue["next_action"])}',
                  f'- Owner: {_md(issue.get("owner") or "To be assigned")}',
                  f'- Deadline: {_md(issue.get("deadline") or "Unverified or unspecified")}']
        for risk in issue["risk_classifications"]:
            lines.append(f'- Risk {risk["level"]}: {_md(risk["next_action"])}')
        if issue.get("missing_document"):
            lines.append(f'- Missing document: {_md(issue["missing_document"])}')
        if issue.get("constraint_check"):
            lines.append(f'- Contract or stage check: {_md(issue["constraint_check"])}')
        for source in issue["sources"]:
            doc = documents[source["document_id"]]
            lines.append(f'- {_md(doc["id"])} · {_md(doc["name"])} · {_md(doc["version"])} · '
                         f'{_md(source["locator"])} · {source["weight"]} — {_md(source["fact"])}')
    file.write(("\n".join(lines) + "\n").encode("utf-8"))


def generate(data, output):
    data = deepcopy(data)
    matter, documents, issues = _validate(data)
    external = sorted(
        (issue for issue in issues.values()
         if issue["recipient"] == "seller_solicitor" and issue["kind"] != "answered"),
        key=lambda issue: GROUPS.index(issue["subject"]),
    )
    numbers = {issue["id"]: i for i, issue in enumerate(external, 1)}
    with private_revision(output) as open_file:
        with open_file("Enquiries_Raised.docx") as file:
            write_word(file, matter, external, numbers)
        with open_file("Internal_Evidence.md") as file:
            write_schedule(file, matter, data["coverage"], documents, issues, numbers)
        tracker = {
            "tracker_version": 1, "matter": matter, "review_status": "pending",
            "documents": list(documents.values()), "coverage": data["coverage"],
            "items": [
                {**issue, "enquiry_number": numbers.get(identifier), "sent_on": None,
                 "status": "answered_in_pack_review_pending" if issue["kind"] == "answered" else "outstanding",
                 "replies": [], "assessment": None, "referrals": [], "reviewer_decisions": []}
                for identifier, issue in issues.items()
            ],
        }
        with open_file("Enquiry_Tracker.json") as file:
            file.write((json.dumps(tracker, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local evidenced review JSON")
    parser.add_argument("--output", type=Path, required=True, help="New private revision directory")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        generate(data, args.output)
    except ImportError:
        parser.exit(2, "Install the repository documents extra (python-docx).\n")
    except (OSError, ValueError, TypeError) as error:
        parser.exit(2, f"Unable to generate enquiries: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
