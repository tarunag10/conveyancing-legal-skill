"""Synthetic, no-client-data regression tests for new v0.5.4 safeguards."""
import copy
import hashlib
import tempfile
from pathlib import Path
import unittest
from test_pack_assurance import example
from conveyancing_skill.pack_assurance import validate, generate_schedule
from conveyancing_skill.pack_ingest import inventory_directory


class V054IntegrityTests(unittest.TestCase):
    def codes(self,r,root=None):
        return {x['code'] for x in validate(r,source_root=root)['errors']}

    def test_duplicate_false_hash_comparison_rejected(self):
        r=example();r['documents'][0]['sha256']='a'*64
        r['documents'].append({'id':'D-02','name':'Copy','status':'duplicate','sha256':'b'*64,'duplicate_sha256':'b'*64,'duplicate_of':'D-01'})
        self.assertIn('duplicate_unverified',self.codes(r))

    def test_duplicate_without_actual_file_check_blocks(self):
        r=example();r['documents'][0]['sha256']='a'*64
        r['documents'].append({'id':'D-02','name':'Copy','status':'duplicate','sha256':'a'*64,'duplicate_of':'D-01'})
        self.assertIn('duplicate_file_check_not_run',self.codes(r))

    def test_duplicate_cycle_and_missing_canonical_block(self):
        r=example();r['documents'][0]['status']='duplicate';r['documents'][0]['duplicate_of']='D-02';r['documents'][0]['sha256']='a'*64
        r['documents'].append({'id':'D-02','name':'copy','status':'duplicate','sha256':'a'*64,'duplicate_of':'D-01'})
        self.assertIn('duplicate_cycle_or_invalid_target',self.codes(r))

    def test_real_duplicate_bytes_and_bad_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'first.pdf').write_bytes(b'example')
            (root/'copy.pdf').write_bytes(b'example')
            sha=hashlib.sha256(b'example').hexdigest()
            r=example()
            r['documents'][0].update(name='first.pdf',source_path='first.pdf',sha256=sha)
            r['documents'].append({'id':'D-02','name':'copy.pdf','source_path':'copy.pdf','sha256':sha,'status':'duplicate','duplicate_of':'D-01'})
            self.assertTrue(validate(r,source_root=root)['complete'])
            (root/'copy.pdf').write_bytes(b'other')
            self.assertIn('source_hash_mismatch',self.codes(r,root))
            self.assertIn('duplicate_bytes_mismatch',self.codes(r,root))

    def test_source_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=example();r['documents'][0].update(source_path='../hidden.pdf',sha256='a'*64)
            self.assertIn('source_file_unavailable',self.codes(r,Path(tmp)))

    def test_cross_document_expiry_before_completion(self):
        r=example(True)
        r['time_sensitive_documents']=[{'type':'epc','document_id':'D-01','locator':'p.1','expires_on':'2027-01-21'}]
        self.assertIn('expiry_before_completion',self.codes(r))
        r['time_sensitive_documents'][0].update(resolution='verified_resolved',resolution_evidence='D-01 renewal certificate')
        self.assertNotIn('expiry_before_completion',self.codes(r))

    def test_multi_unit_coverage_detects_missing_unit(self):
        r=example();r['multi_unit_site']=True
        r['unit_register']={'expected_units':['Flat 1','Flat 2'],'entries':[{
            'unit':'Flat 1',**{key:{'status':'evidenced','document_ids':['D-01']} for key in ('epc','occupation','title_or_lease','planning','drainage')}
        }]}
        self.assertIn('unit_missing',self.codes(r))
        r['unit_register']['entries'][0]['epc']={'status':'missing'}
        self.assertIn('unit_unverified',self.codes(r))

    def test_email_pointer_not_substitute_for_artifact(self):
        r=example();r['report_artifacts']['email_text']='This email omitted the finding.'
        self.assertIn('finding_not_in_actual_artifact',self.codes(r))
        r=example(True);r['report_artifacts']['schedule_text']='Wrong schedule'
        self.assertIn('contract_not_in_actual_artifact',self.codes(r))

    def test_markers_without_substance_rejected(self):
        r=example(True)
        r['report_artifacts']['schedule_text']='Legal Pack Schedule '+ ' '.join('[CT:'+k+']' for k in r['contract_terms'])
        self.assertIn('contract_not_in_actual_artifact',self.codes(r))
        r=example();r['report_artifacts']['email_text']='email [F-1] plus Legal Pack Schedule'
        self.assertIn('finding_not_in_actual_artifact',self.codes(r))

    def test_schedule_generation_contains_findings_and_contract(self):
        r=example(True)
        schedule=generate_schedule(r)
        self.assertIn('[F-1] Fictional obligation',schedule)
        self.assertIn('[CT:completion_period] sample provision',schedule)
        r['report_artifacts']['schedule_text']=schedule
        self.assertTrue(validate(r)['complete'])

    def test_multiple_epcs_require_unit_matrix(self):
        r=example()
        r['documents'].append({'id':'D-02','name':'Flat 2 EPC.pdf','document_type':'epc','status':'reviewed','total_pages':1,'reviewed_pages':[1],'visual_pages_required':[],'visual_pages_reviewed':[],'source_locator':'synthetic page'})
        r['documents'].append({'id':'D-03','name':'Flat 4 EPC.pdf','document_type':'epc','status':'reviewed','total_pages':1,'reviewed_pages':[1],'visual_pages_required':[],'visual_pages_reviewed':[],'source_locator':'synthetic page'})
        codes=self.codes(r)
        self.assertIn('epc_expiry_not_reconciled',codes)
        self.assertIn('multi_unit_review_needed',codes)

    def test_reference_schedule_must_appear_in_email(self):
        r=example();r['report_artifacts']['email_text']='email [F-1]'
        self.assertIn('schedule_not_referenced',self.codes(r))

    def test_ingestion_hashes_real_files_and_never_claims_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'a.txt').write_bytes(b'fixture data for byte hashing');(root/'b.txt').write_bytes(b'fixture data for byte hashing')
            inv=inventory_directory(root)
            self.assertEqual(len(inv['documents']),2)
            self.assertEqual(inv['documents'][1]['duplicate_of'],inv['documents'][0]['id'])
            self.assertEqual(inv['documents'][0]['status'],'unassessed')
            self.assertEqual(inv['documents'][1]['status'],'duplicate')
            self.assertEqual(inv['documents'][0]['reviewed_pages'],[])

if __name__=='__main__':unittest.main()
