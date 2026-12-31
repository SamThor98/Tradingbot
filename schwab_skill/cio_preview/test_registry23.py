import json,hashlib,unittest
from pathlib import Path
from unittest.mock import patch
from starlette.requests import Request
import source_registry_route as route
import source_registry_static as static
ROOT=Path(__file__).resolve().parent
PARENT=json.loads((ROOT/'inputs/active18.json').read_bytes())
D=json.loads((ROOT/'out/source_registry.json').read_bytes())

def request(query=b''):
    return Request({'type':'http','method':'GET','path':'/api/research-desk/source-registry','headers':[],'query_string':query})

def body(response):return json.loads(response.body)['data']

class Registry23(unittest.TestCase):
    def test_exact_23(self):
        self.assertEqual(D['sources'][:18],PARENT['sources']);self.assertEqual(D['registered_rows'],23);self.assertEqual(D['deployed_registered_rows'],18);self.assertEqual(D['staged_candidate_rows'],5);self.assertEqual(D['existing_catalog_sources'],16);self.assertEqual(D['catalog_checked_at'],PARENT['catalog_checked_at']);self.assertEqual(D['ttm_unique_receipts'],135);self.assertFalse(D['ttm_receipts_additive']);self.assertFalse(D['annual_receipts_additive']);self.assertEqual(body(route.research_source_registry(request(),operator_authorized=True,all_four_hosts_verified=True,all_five_hosts_verified=True)),D)
    def test_all_gates_pre_io(self):
        with patch.object(static,'bounded_read',side_effect=AssertionError('I/O forbidden')):
            for k in ['operator_authorized','all_four_hosts_verified','all_five_hosts_verified']:
                for val in [False,None,1,'true']:
                    opts={'operator_authorized':True,'all_four_hosts_verified':True,'all_five_hosts_verified':True};opts[k]=val;self.assertFalse(body(route.research_source_registry(request(),**opts))['authorized'])
            for q in [b'as_of=',b'as_of=2026-12-29',b'path=../x',b'x=1&x=2',b'all_five_hosts_verified=true']:
                self.assertFalse(body(route.research_source_registry(request(q),operator_authorized=True,all_four_hosts_verified=True,all_five_hosts_verified=True))['authorized'])
    def test_tamper(self):
        import copy
        for fn in [lambda x:x.update(registered_rows=24),lambda x:x.update(existing_catalog_sources=17),lambda x:x['sources'][22].update(retrieval_date='now'),lambda x:x['sources'][20].update(coverage_present=8),lambda x:x['sources'][0].update(retrieval_date='2026-12-30'),lambda x:x.update(promotion=True),lambda x:x['sources'][21]['pin'].update(bytes=1)]:
            v=copy.deepcopy(D);fn(v);v['payload_digest']=hashlib.sha256(static.canonical(v)).hexdigest();self.assertFalse(static.matches(v))
        for val in [None,b'{}',b'x'*static.SIZE]:
            with patch.object(static,'bounded_read',return_value=val):self.assertIsNone(static.load_canonical_payload(operator_authorized=True,all_four_hosts_verified=True,all_five_hosts_verified=True))
if __name__=='__main__':unittest.main()
