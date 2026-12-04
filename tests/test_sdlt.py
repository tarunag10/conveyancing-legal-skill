"""Synthetic transactions only: test legal decision boundaries, not client facts."""
import copy
import json
import unittest
from pathlib import Path
from conveyancing_skill.sdlt import estimate_assessed_sdlt
from conveyancing_skill.engine import tax_estimate, LegalReviewRequired

FIXTURE=Path(__file__).resolve().parents[1]/'examples/sdlt-joint-synthetic.json'

def f(v): return {'value':v,'evidence':['synthetic D1 p1']}

class JointSDLTTests(unittest.TestCase):
    def setUp(self): self.case=json.loads(FIXTURE.read_text())
    def result(self): return estimate_assessed_sdlt(self.case)
    def blocked(self):
        r=self.result(); self.assertIsNone(r['regime']); self.assertIsNone(r['calculation']); return r
    def test_replacer_and_additional_whole_price(self):
        r=self.result(); self.assertEqual(r['regime'],'higher');self.assertEqual(r['calculation']['tax'],'20000.00')
        self.assertFalse(r['people'][0]['condition_D']);self.assertTrue(r['people'][1]['higher_rate_trigger'])
    def test_all_standard(self):
        self.case['purchasers'][1]['worldwide_interests']=f([])
        self.assertEqual(self.result()['calculation']['tax'],'5000.00')
    def test_ownership_percentage_irrelevant(self):
        self.case['purchasers'][1]['purchase_share_percent']='1'
        self.assertEqual(self.result()['calculation']['tax'],'20000.00')
    def test_worldwide_share_value_threshold(self):
        item=self.case['purchasers'][1]['worldwide_interests']['value'][0]
        item['country']='India';item['share_market_value_gbp']=f('39999.99')
        self.assertEqual(self.result()['regime'],'standard')
        item['share_market_value_gbp']=f('40000');self.assertEqual(self.result()['regime'],'higher')
    def test_subject_lease_condition_B(self):
        self.case['subject_to_lease_over_21_years']=f(True)
        self.assertEqual(self.result()['regime'],'standard')
    def test_other_interest_reversion_ignored(self):
        self.case['purchasers'][1]['worldwide_interests']['value'][0]['subject_to_lease_over_21_years']=f(True)
        self.assertEqual(self.result()['regime'],'standard')
    def test_low_consideration(self):
        self.case['consideration']=f('39999');self.assertEqual(self.result()['regime'],'standard')
        self.case['consideration']=f('40000');self.assertEqual(self.result()['regime'],'higher')
    def test_nonpurchasing_spouse_triggers(self):
        spouse=copy.deepcopy(self.case['purchasers'][1]);spouse['id']='spouse'
        self.case['purchasers'][1]['worldwide_interests']=f([])
        self.case['purchasers'][0]['spouse_status']=f('living_together')
        self.case['purchasers'][0]['spouse']=spouse
        self.assertEqual(self.result()['regime'],'higher')
    def test_spouse_missing_blocks(self):
        self.case['purchasers'][0]['spouse_status']=f('living_together');self.blocked()
    def test_separated_requires_evidence(self):
        self.case['purchasers'][0]['spouse_status']=f('permanently_separated')
        self.assertEqual(self.result()['regime'],'higher')
        self.case['purchasers'][0]['spouse_status']['evidence']=[];self.blocked()
    def test_missing_every_material_fact_blocks(self):
        original=copy.deepcopy(self.case)
        paths=[(None,k) for k in self.case if k!='purchasers']+[(0,k) for k in self.case['purchasers'][0] if k!='id']
        for index,key in paths:
            with self.subTest(key=key,index=index):
                self.case=copy.deepcopy(original)
                target=self.case if index is None else self.case['purchasers'][index]
                target.pop(key);self.blocked()
    def test_unknown_cannot_override_known_higher_trigger(self):
        self.case['purchasers'][0]['sdlt_residence']=f('unknown')
        self.assertTrue(self.blocked()['known_higher_rate_trigger'])
    def test_nonresident_and_spouse_deeming_specialist(self):
        self.case['purchasers'][0]['sdlt_residence']=f('nonresident');self.blocked()
    def test_pending_sale_no_discount_or_promised_refund(self):
        self.case['purchasers'][1]['replacement']=f('sale_pending')
        r=self.result();self.assertEqual(r['calculation']['tax'],'20000.00');self.assertEqual(r['refund_review']['status'],'not_determined')
    def test_replacement_conditions_each_required(self):
        original=copy.deepcopy(self.case)
        for key in ('intends_new_main_home','old_home_main_within_three_years','purchaser_and_relevant_spouse_fully_disposed','no_intervening_main_home_acquisition'):
            self.case=copy.deepcopy(original);self.case['purchasers'][0][key]=f(False);self.blocked()
    def test_replacement_disposal_window(self):
        self.case['purchasers'][0]['disposal_date']=f('2023-12-04');self.assertEqual(self.result()['regime'],'higher')
        for d in ('2023-12-03','2026-12-05','invalid'):
            self.case['purchasers'][0]['disposal_date']=f(d);self.blocked()
    def test_special_exceptions_stop(self):
        for flag in ('inherited_50_percent','trust','minor','divorce_order','spouse_transfer','further_share','first_time_buyer_relief','linked','mixed_use','company','transition'):
            self.case['special_factors']=f([flag]);self.blocked()
    def test_inheritance_interest_requires_review(self):
        self.case['purchasers'][1]['worldwide_interests']['value'][0]['exceptions']=f(['inherited']);self.blocked()
    def test_no_beneficial_interest_not_silently_excluded(self):
        self.case['purchasers'][1]['beneficial_interest']=f(False);self.blocked()
    def test_wales_preserved(self):
        self.case['jurisdiction']=f('wales');self.blocked()
        self.assertEqual(tax_estimate('wales',300000,'2026-12-04',False,acknowledge_simple=True)['tax'],'4500.00')
    def test_malformed_values_no_fallback(self):
        for v in ('NaN','Infinity',-1,True,None):
            self.case['consideration']=f(v);self.blocked()
    def test_duplicate_ids_and_empty_buyers(self):
        self.case['purchasers'][1]['id']='A';self.blocked()
        self.case['purchasers']=[];self.blocked()
    def test_future_and_historical_dates(self):
        for d in ('2027-01-01','2025-03-31','bad'):
            self.case['effective_date']=f(d);self.blocked()
    def test_residence_day_boundaries_and_invalid_types(self):
        for days in (182, 366, True, '183'):
            self.case['purchasers'][0]['uk_days_in_365_ending_effective_date']=f(days);self.blocked()
        self.case['purchasers'][0]['uk_days_in_365_ending_effective_date']=f(183)
        self.assertEqual(self.result()['regime'],'higher')
    def test_conflicting_spouse_profile(self):
        spouse=copy.deepcopy(self.case['purchasers'][1])
        spouse['worldwide_interests']=f([])
        self.case['purchasers'][0]['spouse_status']=f('living_together')
        self.case['purchasers'][0]['spouse']=spouse
        self.blocked()
    def test_legacy_arithmetic_not_eligibility(self):
        r=tax_estimate('england',300000,'2026-12-04',False,acknowledge_simple=True)
        self.assertIn('NOT ASSESSED',r['eligibility_status'])
        with self.assertRaises(LegalReviewRequired): tax_estimate('england',300000,'2026-12-04','false',acknowledge_simple=True)

if __name__=='__main__': unittest.main()
