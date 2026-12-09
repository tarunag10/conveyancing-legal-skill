"""Synthetic, client-free regressions for OS1/OS2 source dates."""
import unittest
from conveyancing_skill.priority_search_dates import search_from_date_issue


def example(form="OS1", proposed="4 December 2026", source="2026-12-04"):
    return {
        "form": form,
        "fields": {
            "2.title_number": {"value": "ZZ900001", "evidence": ["REGISTER"]},
            ("7.search_from_date" if form == "OS1" else "8.search_from_date"): {"value": proposed, "evidence": ["REGISTER"]},
        },
        "evidence": {"REGISTER": {"status": "reviewed", "document": "Synthetic register", "locator": "Entries subsisting header"}},
        "search_from_basis": {
            "type": "official_copy", "title_number": "ZZ900001", "entries_subsisting_date": source,
            "document": "Synthetic register", "locator": "Entries subsisting header", "evidence_id": "REGISTER",
        },
    }


class PrioritySearchDateUnitTests(unittest.TestCase):
    def issue(self, record):
        return search_from_date_issue(record, record["fields"]["7.search_from_date" if record["form"] == "OS1" else "8.search_from_date"])

    def test_matching_official_copy_date_os1_and_os2(self):
        for form in ("OS1", "OS2"):
            with self.subTest(form=form):
                self.assertIsNone(self.issue(example(form=form)))

    def test_earlier_day_flagged(self):
        self.assertEqual(self.issue(example(proposed="3 December 2026")),
                         "search_from_date_mismatch_with_subsisting_entries")

    def test_next_day_flagged(self):
        self.assertEqual(self.issue(example(proposed="5 December 2026")),
                         "search_from_date_mismatch_with_subsisting_entries")

    def test_edition_date_flagged(self):
        self.assertEqual(self.issue(example(proposed="15 June 2023")),
                         "search_from_date_mismatch_with_subsisting_entries")

    def test_unsupported_or_ambiguous_date_flagged(self):
        self.assertEqual(self.issue(example(proposed="04/12/26")),
                         "search_from_date_invalid_or_missing")

    def test_source_basis_missing(self):
        data=example();del data["search_from_basis"]
        self.assertEqual(self.issue(data),"register_source_basis_missing")

    def test_source_title_mismatch(self):
        data=example();data["search_from_basis"]["title_number"]="ZZ900002"
        self.assertEqual(self.issue(data),"register_source_title_mismatch")

    def test_unreviewed_source_fails(self):
        data=example();data["evidence"]["REGISTER"]["status"]="pending"
        self.assertEqual(self.issue(data),"register_source_evidence_not_reviewed_or_inconsistent")

    def test_missing_field_source_reference_fails(self):
        data=example();data["fields"]["7.search_from_date"]["evidence"]=[]
        self.assertEqual(self.issue(data),"register_source_evidence_not_cited_in_field")

    def test_valid_remote_register_view(self):
        data=example();data["search_from_basis"]["type"]="remote_register_view"
        self.assertIsNone(self.issue(data))

    def test_parent_title_requires_explicit_pending_case(self):
        data=example();data["search_from_basis"]["type"]="parent_title_official_copy"
        data["search_from_basis"]["title_number"]="ZZ900000"
        self.assertEqual(self.issue(data),"parent_title_requires_pending_first_registration_review")
        data["pending_first_registration"]=True
        self.assertIsNone(self.issue(data))

    def test_issue_date_is_irrelevant_when_register_source_matches(self):
        data=example();data["official_copy_issue_date"]="2026-12-05"
        self.assertIsNone(self.issue(data))


class DraftIntegrationTests(unittest.TestCase):
    def test_draft_value_needs_subsisting_source(self):
        from conveyancing_skill.hmlr_forms import prepare
        record = example()
        for form in ("OS1", "OS2"):
            with self.subTest(form=form):
                record = example(form=form)
                key = "7.search_from_date" if form == "OS1" else "8.search_from_date"
                self.assertEqual(prepare(record)["fields"][key]["status"], "draft_value")
                record["search_from_basis"]["entries_subsisting_date"] = "2026-12-03"
                blocked = prepare(record)["fields"][key]
                self.assertEqual(blocked["status"], "manual_review")
                self.assertIsNone(blocked["value"])
                self.assertEqual(blocked["issue"], "search_from_date_mismatch_with_subsisting_entries")
                record["search_from_basis"]["entries_subsisting_date"] = "2026-12-04"

    def test_missing_basis_is_never_auto_filled(self):
        from conveyancing_skill.hmlr_forms import prepare
        record = example();record.pop("search_from_basis")
        key = "7.search_from_date"
        field=prepare(record)["fields"][key]
        self.assertEqual(field["status"], "manual_review")
        self.assertIsNone(field["value"])
