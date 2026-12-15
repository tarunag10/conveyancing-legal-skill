"""Evidence-gated PG67 / PG19 checks; no authentication or legal approval."""
from datetime import date
import re

PG67 = "hmlr_pg67"
PG19 = "hmlr_pg19"
PG82 = "hmlr_pg82"
SOURCE_URLS = {
    PG67: "https://www.gov.uk/government/publications/evidence-of-identity-conveyancers/practice-guide-67-evidence-of-identity-conveyancers",
    PG19: "https://www.gov.uk/government/publications/notices-restrictions-and-protection-of-third-party-interests-pg19/practice-guide-19-notices-restrictions-and-the-protection-of-third-party-interests-in-the-register",
    PG82: "https://www.gov.uk/government/publications/electronic-signatures-accepted-by-hm-land-registry-pg82/practice-guide-82-electronic-signatures-accepted-by-hm-land-registry",
}
CHANGE = date(2026, 12, 14)
CONVEYANCERS = ("authorised_conveyancer", "public_officer",
                "cilex_conveyancing_practitioner", "chartered_legal_executive_conveyancing")
ID_ONLY = ("chartered_legal_executive", "clc_licensed_probate_practitioner", "scottish_solicitor")
ID3 = ("medical_doctor", "dentist", "chartered_or_certified_accountant",
       "regulated_financial_adviser", "member_of_parliament", "member_of_senedd")
CILEX_TITLES = {
    "cilex_conveyancing_practitioner": "cilex conveyancing practitioner",
    "chartered_legal_executive_conveyancing": "chartered legal executive (conveyancing)",
}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _check(data, keys):
    return all(data.get(key) is True for key in keys)


def _refs(data, keys):
    return all(_text(data.get(key)) for key in keys)


def _date(value):
    try:
        return date.fromisoformat(value) if isinstance(value, str) and len(value) == 10 else None
    except ValueError:
        return None


def identity_findings(records):
    """Check claimed identity verifier route separately from certification."""
    if not isinstance(records, list):
        return [("IDENTITY-RECORD", "Identity verifications must be an array", PG67)]
    findings = []
    for i, row in enumerate(records, 1):
        def add(code, message):
            findings.append((f"IDENTITY-{i}-{code}", message, PG67))
        if not isinstance(row, dict):
            add("RECORD", "Identity verification must be an object")
            continue
        role, form = row.get("role"), row.get("form")
        if not _refs(row, ("professional_evidence_ref", "identity_evidence_ref")) or row.get("professional_status_checked") is not True:
            add("EVIDENCE", "Verify professional status and link identity evidence")
        if form in ("ID1", "ID2"):
            if role in CONVEYANCERS:
                if row.get("personal_conveyancing_authority_confirmed") is not True:
                    add("AUTHORITY", "Confirm personal reserved-instrument authority or qualifying public-officer capacity")
            elif role in ID_ONLY:
                pass
            elif role == "overseas_lawyer_or_notary":
                if not _check(row, ("resident_overseas", "uk_conveyancer_not_possible", "local_practice_authority_confirmed",
                                    "authority_evidence_language_checked")):
                    add("ROUTE", "Check PG67 overseas identity route and authority/translation evidence")
            elif role == "serving_armed_forces_officer":
                if not _check(row, ("both_serving_together_overseas", "verifier_passport_number_recorded")):
                    add("ROUTE", "Check PG67 overseas armed-forces conditions")
            else:
                add("ROLE", "Role is not established as eligible for ID1/ID2")
            if row.get("video_call_used") is True and not _refs(row, ("id5_evidence_ref", "video_screenshot_ref")):
                add("VIDEO", "Link ID5 and screenshot for conveyancer video verification")
        elif form == "ID3":
            if role not in ID3:
                add("ROLE", "Role is not in PG67's current ID3 list")
            if not _check(row, ("currently_practising", "independent_of_subject_and_transaction",
                                "id3_route_conditions_checked")):
                add("ROUTE", "Check active practice, independence and all PG67 ID3 conditions")
        else:
            add("FORM", "Identify ID1/ID2/ID3 route; review exceptions separately")
    return findings


def counter_fraud_restriction(row):
    kind = row.get("kind")
    wording = row.get("wording")
    return (kind in ("form_ll", "company_counter_fraud")
            or "counter_fraud_certificate" in row
            or (_text(wording) and bool(re.search(
                r"\bform\s+ll\b|\bcounter[ -]fraud\b|same\s+(?:person|company)\s+as\s+the\s+proprietor",
                wording, re.I))))


def certificate_findings(row):
    """Check a claimed certificate (or separately evidenced non-certificate route)."""
    if not counter_fraud_restriction(row):
        return []
    findings = []
    def add(code, message, source=PG19):
        findings.append((code, message, source))
    if row.get("compliance_route") == "other":
        if "counter_fraud_certificate" in row:
            add("ROUTE-CONFLICT", "Resolve conflicting certificate and alternative compliance routes")
        if not _refs(row, ("alternative_route_evidence_ref", "wording")) or row.get("alternative_route_reviewed_by_practitioner") is not True:
            add("ROUTE", "Establish lawful non-certificate route against actual restriction and evidence")
        return findings
    cert = row.get("counter_fraud_certificate")
    if not isinstance(cert, dict):
        add("RECORD", "Provide separate counter-fraud certificate and certifier record")
        return findings
    role = cert.get("role")
    if role not in CONVEYANCERS:
        add("ROLE", "Role does not establish personal eligibility to give the counter-fraud certificate")
    if not _check(cert, ("personal_conveyancing_authority_confirmed", "professional_status_checked")) or not _refs(cert, ("professional_evidence_ref",)):
        add("AUTHORITY", "Verify individual authority under rule 217A(2) at the relevant time")
    designation = cert.get("professional_designation")
    if isinstance(role, str) and role in CILEX_TITLES:
        if not _text(designation) or designation.strip().casefold() != CILEX_TITLES[role]:
            add("DESIGNATION", "Use the precise CILEX conveyancing professional designation")
    elif not _text(designation) or designation.strip().casefold() in (
            "cilex practitioner", "chartered legal executive", "paralegal", "licensed probate practitioner",
            "scottish solicitor", "doctor", "dentist", "accountant"):
        add("DESIGNATION", "Record the individual's professional designation")
    if not _check(cert, ("personally_signed", "signed_in_own_name", "first_person_certificate",
                         "restriction_wording_matched", "authenticity_checked")) or not _refs(cert, ("certificate_evidence_ref", "signer_name",)):
        add("PERSONAL", "Check actual certificate, personal own-name signature, first-person wording and authenticity")
    if not _text(row.get("wording")):
        add("WORDING", "Link the exact operative restriction wording")
    wording = row.get("wording")
    if (row.get("kind") == "company_counter_fraud" or
            (_text(wording) and re.search(r"company counter[ -]fraud|same\s+company\s+as\s+the\s+proprietor", wording, re.I))):
        if cert.get("company_officer_requirements_reviewed") is not True:
            add("COMPANY", "Review company identity and the actual restriction's officer requirements")
    method = cert.get("signature_method")
    signed = _date(cert.get("signed_date"))
    if signed is None:
        add("DATE", "Establish certificate signing date and applicable practice")
    elif signed < CHANGE and cert.get("historical_practice_reviewed") is not True:
        add("DATE", "Review historical professional and signing requirements without assuming retroactivity")
    if method == "simple_electronic":
        if signed is None or signed < CHANGE:
            add("SIGNATURE-DATE", "Review historical/transitional signing practice; do not assume retrospective acceptance", PG19)
        if not _check(cert, ("intent_to_authenticate_confirmed", "pg82_section7_checked")):
            add("SIGNATURE", "Confirm PG82 section 7 method and intention to authenticate", PG82)
    elif method != "wet_ink":
        add("SIGNATURE", "Establish accepted wet ink or simple electronic certificate signature route")
    return findings
