"""Prepare an unsigned AP1 review record from structured evidence."""
import argparse
import json
import re
from decimal import Decimal
from pathlib import Path

WORD_URL = "https://assets.publishing.service.gov.uk/media/6afc4dc3bbb9d6dfe1745bd7/AP1__2026-11-23_.doc"
WORD_SHA256 = "2ddd3de16dd70b5192767d89cf55a2dede0c149e9271cd0545ffbe3f58219521"
REVISION = "11/26"

# Row, cell and paragraph in the first application table after LibreOffice import.
# A non-empty prefix identifies an existing label to append to.
TEXT_FIELDS = {
    "1.authority": (0, 3, 1, ""),
    "1.postcode": (0, 3, 2, "Full postcode of property (if any):"),
    "2.titles": (1, 3, 1, ""),
    "3.part_description": (4, 3, 1, ""),
    "4.total_fee": (11, 7, 0, ""),
    "6.applicants": (19, 3, 1, ""),
    "6.uk_number": (19, 3, 7, ""),
    "6.overseas_territory": (19, 3, 10, ""),
    "6.overseas_entity_id": (19, 3, 12, ""),
    "6.overseas_uk_number": (19, 3, 14, ""),
    "7.key": (21, 8, 0, ""),
    "7.name": (22, 3, 0, "Name:"),
    "7.address": (22, 3, 2, ""),
    "7.email": (22, 3, 5, "Email address:"),
    "7.reference": (22, 3, 6, "Reference:"),
    "7.phone": (24, 3, 0, "Phone no:"),
    "7.fax": (24, 6, 0, "Fax no:"),
    "9.addresses": (30, 3, 1, ""),
    "10.chargee": (31, 2, 1, ""),
    "10.addresses": (31, 2, 2, ""),
    "10.uk_number": (31, 2, 8, ""),
    "10.overseas_territory": (31, 2, 11, ""),
    "10.overseas_uk_number": (31, 2, 13, ""),
}
CHECK_FIELDS = {
    "3.scope": {"whole": "Check1", "part": "Check2"},
    "4.payment": {"cheque_or_postal_order": "Check3", "direct_debit": "Check4"},
    "9.option": {"property": "Check7", "instrument": "Check8", "current": "Check9", "specified": "Check10"},
}
MANUAL_FIELDS = {
    "11.disclosure", "12.identity_route", "13.representation", "13.identity_review",
    "14.representation", "14.identity_review",
}
RESERVED = {
    "8.notification": "HMLR no longer sends this notification",
    "15.signature": "Authorised human only",
    "15.date": "Authorised human only",
}
DERIVED = {"2.titles", "4.total_fee"}
ROUTES = {
    "correction", "rectification", "alteration", "court_order", "deed_amendment",
    "name_change", "address_change", "property_description", "transfer", "assent",
    "lease", "charge", "discharge", "release", "restriction", "notice",
    "boundary_agreement", "amalgamation", "subdivision", "other",
}


def prepare(record):
    """Return a field-level log and open checks. Evidence claims still require human review."""
    log = {}
    issues = []
    evidence = record.get("evidence", {})
    checked = record.get("checks", {})
    fields = record.get("fields", {})
    inputs = set(TEXT_FIELDS) | set(CHECK_FIELDS) | MANUAL_FIELDS
    if fields.keys() - (inputs - DERIVED):
        raise ValueError("Input contains unknown, derived or reserved fields")

    def read(field, entry, *, manual=False):
        entry = entry or {}
        value = entry.get("value")
        refs = entry.get("evidence", [])
        if not isinstance(refs, list) or not all(isinstance(ref, str) for ref in refs):
            raise ValueError(f"{field}: evidence must be a list of source IDs")
        if value is not None and (
            not isinstance(value, str) or any(ord(ch) < 32 for ch in value)
        ):
            raise ValueError(f"{field}: use plain single-line text")
        if not value or not value.strip():
            status = "blank"
        elif not refs or any(
            ref not in evidence
            or not evidence[ref].get("document")
            or not evidence[ref].get("locator")
            or evidence[ref].get("status") != "reviewed"
            for ref in refs
        ):
            status = "unsupported"
            issues.append(f"{field}: evidence missing, unresolved or unreviewed")
        else:
            status = "manual_review" if manual else "draft_value"
        log[field] = {"status": status, "value": value if status != "unsupported" else None,
                      "evidence": refs}
        return value if status in {"draft_value", "manual_review"} else None

    route = record.get("channel")
    if route not in {"post", "drs", "business_gateway"}:
        issues.append("Confirm permitted application channel")
    for field in sorted(inputs - DERIVED):
        value = read(field, fields.get(field), manual=field in MANUAL_FIELDS)
        if value and field in CHECK_FIELDS and value not in CHECK_FIELDS[field]:
            raise ValueError(f"{field}: unknown option")

    def value(field):
        return log.get(field, {}).get("value")

    for field, reason in RESERVED.items():
        log[field] = {"status": "reserved", "value": None, "evidence": [], "reason": reason}

    for field in DERIVED:
        log[field] = {"status": "blank", "value": None, "evidence": []}

    affected = {}
    incomplete_title = False
    for index, title in enumerate(record.get("titles", []), 1):
        field = f"2.title.{index}"
        number = read(field, title.get("number"), manual=True)
        change = read(f"{field}.requested_entry", title.get("requested_entry"), manual=True)
        current = read(f"{field}.current_entry", title.get("current_entry"), manual=True)
        if not current:
            issues.append(f"{field}: identify the existing entry or confirm its absence")
        scope = read(f"{field}.scope", title.get("scope"), manual=True)
        if not number or not re.fullmatch(r"[A-Z]{1,5}[0-9]+", number) or not change or scope not in {"whole", "part"}:
            issues.append(f"{field}: confirm title, requested entry and whole/part scope")
            incomplete_title = True
        elif number in affected:
            issues.append(f"{field}: duplicate title")
            incomplete_title = True
        else:
            affected[number] = (title["number"]["evidence"], scope)
    if affected and not incomplete_title:
        scopes = {scope for _, scope in affected.values()}
        if scopes != {value("3.scope")}:
            issues.append("Panel 3: reconcile title-by-title scopes and use a manual continuation if mixed")
            log["3.scope"].update(status="manual_review", value=None)
        log["2.titles"] = {"status": "draft_value", "value": ", ".join(affected),
                           "evidence": list(dict.fromkeys(ref for refs, _ in affected.values() for ref in refs))}

    if value("3.scope") == "part" and not value("3.part_description"):
        issues.append("Panel 3: provide an evidenced part description and plan reference")
        log["3.scope"].update(status="manual_review", value=None)

    transactions = record.get("applications", [])
    covered = set()
    total = Decimal(0)
    fees_valid = bool(transactions)
    for index, application in enumerate(transactions, 1):
        prefix = f"4.application.{index}"
        kind = application.get("kind")
        wording = read(f"{prefix}.wording", application.get("wording"), manual=index > 4)
        price = read(f"{prefix}.value", application.get("value"), manual=index > 4)
        fee = read(f"{prefix}.fee", application.get("fee"), manual=index > 4)
        numbers = set(application.get("titles", []))
        if not wording or kind not in ROUTES or not numbers or numbers - affected.keys():
            issues.append(f"{prefix}: confirm classification, wording and affected titles")
            log[f"{prefix}.wording"].update(status="manual_review", value=None)
        covered.update(numbers)
        if price is not None and not re.fullmatch(r"(0|[1-9][0-9]{0,12})(\.[0-9]{1,2})?", price):
            raise ValueError(f"{prefix}: enter the price/value as a non-negative GBP amount")
        if kind == "transfer" and price is None:
            issues.append(f"{prefix}: confirm consideration or value for the transfer")
        if fee is None or not re.fullmatch(r"(0|[1-9][0-9]{0,8})(\.[0-9]{1,2})?", fee) or not application.get("fee_basis"):
            fees_valid = False
            log[f"{prefix}.fee"].update(status="manual_review", value=None)
            issues.append(f"{prefix}: confirm GBP fee and legal basis including any exemption")
        else:
            total += Decimal(fee)
        log[f"{prefix}.fee"]["basis"] = application.get("fee_basis")
        log[f"{prefix}.wording"]["titles"] = sorted(numbers)
        log[f"{prefix}.wording"]["classification"] = kind
    if not transactions or covered != affected.keys():
        issues.append("Panel 4: map the ordered applications to every affected title")
    if fees_valid:
        fee_refs = [ref for index in range(1, len(transactions) + 1)
                    for ref in log[f"4.application.{index}.fee"]["evidence"]]
        log["4.total_fee"] = {"status": "manual_review" if len(transactions) > 4 else "draft_value",
                              "value": f"{total:f}", "evidence": list(dict.fromkeys(fee_refs))}
        if total and route == "post" and not value("4.payment"):
            issues.append("Panel 4: confirm paper payment method")
    if len(transactions) > 4 or len(record.get("documents", [])) > 9:
        issues.append("Confirm overflow and prepare a manual continuation sheet")
    if value("4.payment") == "direct_debit" and not value("7.key"):
        issues.append("Panels 4/7: confirm the authorised direct debit key")
        log["4.payment"].update(status="manual_review", value=None)
    for index, document in enumerate(record.get("documents", []), 1):
        read(f"5.document.{index}", document, manual=index > 9)

    kinds = {application.get("kind") for application in transactions}
    if kinds & {"transfer", "assent", "lease", "charge", "discharge", "release", "court_order", "deed_amendment"}:
        if not any(field.startswith("5.document.") and item["value"] for field, item in log.items()):
            issues.append("Panel 5: identify the evidenced instruments or order actually accompanying the application")
    if "address_change" in kinds and not value("9.option"):
        issues.append("Panel 9: confirm the resulting service addresses")
    if value("9.addresses") and value("9.option") != "specified":
        issues.append("Panel 9: reconcile the selected option with the supplied addresses")
        log["9.addresses"]["status"] = "manual_review"
    if value("9.option") == "specified" and not value("9.addresses"):
        issues.append("Panel 9: supply evidenced specified addresses by proprietor")
        log["9.option"].update(status="manual_review", value=None)
    if "charge" in kinds and not value("10.chargee"):
        issues.append("Panel 10: verify the new charge proprietor")
    if kinds & {"transfer", "lease", "charge", "discharge", "release"} and not value("12.identity_route"):
        issues.append("Panels 12–14: record the applicable identity route or evidenced exception")

    for field in ("1.authority", "2.titles", "3.scope", "6.applicants", "7.name", "7.address"):
        if not value(field):
            issues.append(f"{field}: complete or resolve before sign-off")
    for check in (
        "current_sources", "priority_and_dependencies", "execution_and_certification", "tax",
        "restrictions_and_notices", "identity", "service_addresses", "overriding_interests",
        "third_party_and_lender", "fee_and_channel",
    ):
        check_value = read(f"review.{check}", checked.get(check), manual=True)
        if not check_value:
            issues.append(f"Review open: {check}")

    return {
        "status": "DRAFT — SUPERVISING SOLICITOR APPROVAL REQUIRED",
        "synthetic": record.get("synthetic") is True,
        "form_revision": REVISION,
        "channel": route,
        "fields": dict(sorted(log.items(), key=lambda item: int(item[0].split(".")[0])
                              if item[0][0].isdigit() else 16)),
        "evidence": evidence,
        "open_checks": issues,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("output", type=Path, help="New evidence log JSON in approved private storage")
    parser.add_argument("--official-word", type=Path, help="Optional genuine HMLR AP1 .doc")
    args = parser.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding="utf-8"))
        result = prepare(record)
        args.output = args.output.resolve()
        if not result["synthetic"] and any((directory / ".git").exists() for directory in args.output.parents):
            raise ValueError("Use approved private matter storage outside the Git checkout")
        if args.official_word:
            from .ap1_word import populate_word
            populate_word(args.official_word, args.output, result)
        else:
            with args.output.open("x", encoding="utf-8") as handle:
                json.dump(result, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        parser.exit(2, f"AP1 preparation failed: {exc}\n")


if __name__ == "__main__":
    main()
