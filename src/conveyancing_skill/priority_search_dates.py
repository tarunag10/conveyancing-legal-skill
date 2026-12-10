"""Conservative source-date verification for OS1 / OS2 draft population.

Do not infer a date from edition, issue/download, search order or completion dates.
No official search is performed by this module; verified source metadata remains
subject to inspection by a supervising conveyancer.
"""
from datetime import datetime

_ALLOWED_TYPES = frozenset(("official_copy", "remote_register_view", "parent_title_official_copy"))
_DATE_FORMATS = ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%d/%m/%Y")


def _date(value):
    if not isinstance(value, str) or not value.strip():
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


def search_from_date_issue(record, entry):
    """Return a blocking issue or None when a supported OS1/OS2 date is evidenced.

    A source title can differ only for the explicit pending-first-registration
    parent-title route. The `evidence_id` must refer to a reviewed record and
    must also be cited in the proposed field's own evidence refs.
    """
    value = entry.get("value") if isinstance(entry, dict) else None
    proposed = _date(value)
    if proposed is None:
        return "search_from_date_invalid_or_missing"
    basis = record.get("search_from_basis")
    if not isinstance(basis, dict):
        return "register_source_basis_missing"
    if not isinstance(basis.get("type"), str) or basis["type"] not in _ALLOWED_TYPES:
        return "register_source_type_unverified"
    source_date = _date(basis.get("entries_subsisting_date"))
    if source_date is None:
        return "register_entries_subsisting_date_missing_or_invalid"
    if proposed != source_date:
        return "search_from_date_mismatch_with_subsisting_entries"
    for key in ("title_number", "document", "locator", "evidence_id"):
        if not isinstance(basis.get(key), str) or not basis[key].strip():
            return "register_source_evidence_incomplete"
    fields = record.get("fields", {})
    title_row = fields.get("2.title_number", {})
    target_title = title_row.get("value") if isinstance(title_row, dict) else None
    if not isinstance(target_title, str) or not target_title.strip():
        return "target_title_number_missing"
    if basis["type"] == "parent_title_official_copy":
        if record.get("pending_first_registration") is not True:
            return "parent_title_requires_pending_first_registration_review"
        panel = "7" if record.get("form") == "OS1" else "8"
        mode = fields.get(f"{panel}.search_mode", {})
        if not isinstance(mode, dict) or mode.get("value") != "pending_first_registration":
            return "parent_title_requires_pending_search_mode"
        relationship = record.get("parent_title_relationship")
        if not isinstance(relationship, dict):
            return "parent_title_relationship_missing"
        if (relationship.get("pending_title_number") != target_title
            or relationship.get("parent_title_number") != basis["title_number"]):
            return "parent_title_relationship_mismatch"
        rel_id = relationship.get("evidence_id")
        evidence = record.get("evidence", {})
        rel_source = evidence.get(rel_id, {}) if isinstance(evidence, dict) and isinstance(rel_id, str) else {}
        if (not isinstance(rel_source, dict) or rel_source.get("status") != "reviewed"
            or not all(isinstance(rel_source.get(k), str) and rel_source[k].strip() for k in ("document", "locator"))):
            return "parent_title_relationship_evidence_unreviewed"
    elif record.get("pending_first_registration") is True:
        return "pending_search_requires_supported_parent_basis"
    elif basis["title_number"].strip().upper() != target_title.strip().upper():
        return "register_source_title_mismatch"
    refs = entry.get("evidence")
    if not isinstance(refs, list) or basis["evidence_id"] not in refs:
        return "register_source_evidence_not_cited_in_field"
    evidence = record.get("evidence", {})
    supporting = evidence.get(basis["evidence_id"], {}) if isinstance(evidence, dict) else {}
    if (not isinstance(supporting, dict) or supporting.get("status") != "reviewed"
        or supporting.get("document") != basis["document"]
        or supporting.get("locator") != basis["locator"]):
        return "register_source_evidence_not_reviewed_or_inconsistent"
    return None
