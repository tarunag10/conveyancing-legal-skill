"""Synthetic non-client fixtures for the deterministic pack-assurance gate."""
import copy
import hashlib
import tempfile
from pathlib import Path
from datetime import date
import unittest
from conveyancing_skill.pack_assurance import validate, add_business_days, AUCTION_CONTRACT_TOPICS


def example(auction=False):
    record={
        'review_type':'auction' if auction else 'purchase',
        'supervisor_email_requested':True,
        'validation_execution':'local_python',
        'documents':[{'id':'D-01','name':'Example contract.pdf','status':'reviewed','total_pages':3,'reviewed_pages':[1,2,3], 'visual_pages_required':[3], 'visual_pages_reviewed':[3], 'source_locator':'fictional uploaded source'}],
        'findings':[{'id':'F-1','risk':'R2','material':True,'document_id':'D-01','locator':'p.2 cl.6','fact':'Fictional obligation','report_section':'contract_schedule','action':'raise enquiry','enquiry_or_resolution':'seek confirmation','email_location':'email section 2','evidence_status':'documented'}],
        'report_sections':dict.fromkeys(('inventory','executive_summary','document_analysis','contract_schedule','title_and_deeds','planning_and_works','enquiries','readiness','recommendations','email'),'page 1'),
        'limitations':[],
        'report_artifacts':{'email_text':'Internal email [F-1] Fictional obligation plus Legal Pack Schedule','schedule_title':'Legal Pack Schedule','schedule_text':'Legal Pack Schedule '+ ' '.join('[CT:'+k+'] sample provision' for k in AUCTION_CONTRACT_TOPICS)},
    }
    if auction:
        record['contract_terms']={k:{'status':'evidenced','value':'sample provision','document_id':'D-01','locator':'p.2, cl.6','email_location':'email section 2'} for k in AUCTION_CONTRACT_TOPICS}
        record['possible_trigger_dates']=['2026-12-08','2026-12-09']
        record['deadline_calculations']=[{
            'trigger_date':'2026-12-08','business_days':30,'calculated_date':'2027-01-22',
            'counting_convention':'exclusive_start','excluded_bank_holidays':['2026-12-25','2026-12-28','2027-01-01'],
            'verified_holiday_source':'fictional independent source confirmed for test',
            'contract_locator':'D-01 p.2 cl.6', 'confirmed':False,'trigger_confirmed':False,
        },{
            'trigger_date':'2026-12-09','business_days':30,'calculated_date':'2027-01-25',
            'counting_convention':'exclusive_start','excluded_bank_holidays':['2026-12-25','2026-12-28','2027-01-01'],
            'verified_holiday_source':'fictional independent source confirmed for test',
            'contract_locator':'D-01 p.2 cl.6', 'confirmed':False,'trigger_confirmed':False,
        }]
    return record


class CompletenessAuditTest(unittest.TestCase):
    def codes(self, record):
        return {x['code'] for x in validate(record)['errors']}

    def test_pass_full_purchase(self):
        result=validate(example())
        self.assertTrue(result['complete'],result['errors'])
        self.assertEqual(result['status'],'PREPARED FOR SUPERVISING SOLICITOR REVIEW')

    def test_pass_full_auction(self):
        result=validate(example(True))
        self.assertTrue(result['complete'],result['errors'])

    def test_missing_page_blocks(self):
        rec=example();rec['documents'][0]['reviewed_pages']=[1,2]
        self.assertIn('pages_unreviewed',self.codes(rec))

    def test_unreviewed_plan_blocks(self):
        rec=example();rec['documents'][0]['visual_pages_reviewed']=[]
        self.assertIn('visual_unchecked',self.codes(rec))

    def test_duplicate_name_insufficient(self):
        rec=example();rec['documents'].append({'id':'D-02','name':'Example contract copy.pdf','status':'duplicate','duplicate_of':'D-01'})
        self.assertIn('duplicate_unverified',self.codes(rec))

    def test_missing_document_blocks(self):
        rec=example();rec['documents'].append({'id':'D-02','name':'Unprovided deed','status':'missing','reason':'Referenced in title; request it'})
        self.assertIn('missing_source',self.codes(rec))

    def test_unmapped_material_finding_blocks(self):
        rec=example();rec['findings'][0]['email_location']=''
        self.assertIn('email_omission',self.codes(rec))

    def test_unmapped_payment_blocks_even_low_risk(self):
        rec=example();rec['findings'][0].update(risk='R1',material=False,is_deadline_or_payment=True,email_location='')
        self.assertIn('email_omission',self.codes(rec))

    def test_missing_auction_condition_blocks(self):
        rec=example(True);del rec['contract_terms']['completion_period']
        self.assertIn('contract_term_missing',self.codes(rec))

    def test_unmapped_contract_fee_blocks(self):
        rec=example(True);del rec['contract_terms']['search_reimbursements_and_extra_costs']['email_location']
        self.assertIn('contract_email_omission',self.codes(rec))

    def test_missing_auction_trigger_scenario_blocks(self):
        rec=example(True);rec['deadline_calculations'].pop()
        self.assertIn('trigger_missing',self.codes(rec))

    def test_unsupported_contract_term_blocks(self):
        rec=example(True);rec['contract_terms']['interest_and_default']={'status':'unverified','action':'request conditions'}
        self.assertIn('unverified_contract_term',self.codes(rec))

    def test_wrong_business_day_deadline_blocks(self):
        rec=example(True);rec['deadline_calculations'][0]['calculated_date']='2027-01-19'
        self.assertIn('deadline_mismatch',self.codes(rec))

    def test_missing_holiday_source_blocks(self):
        rec=example(True);rec['deadline_calculations'][0]['verified_holiday_source']=''
        self.assertIn('holidays_unverified',self.codes(rec))

    def test_material_unverified_finding_blocks(self):
        rec=example();rec['findings'][0]['evidence_status']='unverified';rec['findings'][0]['limitation']='Original deed missing'
        self.assertIn('unverified_material_finding',self.codes(rec))

    def test_exact_decimal_reconciliation(self):
        rec=example();rec['financial_checks']=[{'amounts':['500.20','79.01','-10.00'],'expected_total':'569.21','source_locator':'D-01 p.2'}]
        self.assertTrue(validate(rec)['complete'])
        rec['financial_checks'][0]['expected_total']='569.22'
        self.assertIn('finance_mismatch',self.codes(rec))

    def test_invalid_email_section_blocks(self):
        rec=example();del rec['report_sections']['email']
        self.assertIn('report_omission',self.codes(rec))

    def test_invalid_risk_blocks(self):
        rec=example();rec['findings'][0]['risk']='LOW'
        self.assertIn('risk_level',self.codes(rec))

    def test_exclusive_start_business_days(self):
        self.assertEqual(add_business_days(date(2026,12,8),30,{date(2026,12,25),date(2026,12,28),date(2027,1,1)}),date(2027,1,22))
        self.assertEqual(add_business_days(date(2026,12,9),30,{date(2026,12,25),date(2026,12,28),date(2027,1,1)}),date(2027,1,25))

    def test_non_json_shape_blocks(self):
        self.assertFalse(validate([])['complete'])

if __name__=='__main__':
    unittest.main()
