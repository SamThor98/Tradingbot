import unittest, tempfile, json, shutil
from pathlib import Path
from unittest.mock import patch
import housing_rendered_static as s
import housing_rendered_route as r
class T(unittest.TestCase):
    def test_actual(self):
        d=r.handle_housing_rendered(operator_authorized=True,query_items=[])['data']
        self.assertTrue(d['authorized']);self.assertEqual(len(d['rows']),13)
        self.assertEqual(d['rows'][-1]['starts_thousand_saar'],1191)
        self.assertEqual(d['rows'][-1]['permits_thousand_saar'],1191)
        self.assertIsNone(d['raw_sha256']);self.assertFalse(d['latest_vintage_verified']);self.assertFalse(d['pit_qualified'])
    def test_deny_before_read(self):
        with patch.object(r,'assemble',side_effect=AssertionError('disk used')):
            for x in [False,None,1,'true']:
                self.assertEqual(r.handle_housing_rendered(operator_authorized=x,query_items=[])['data']['reason'],'operator_only')
    def test_query_before_read(self):
        with patch.object(r,'assemble',side_effect=AssertionError('disk used')):
            for q in [[('x','1')],[('as_of','2026-12-29')],[('as_of','x'),('as_of','x')]]:
                self.assertEqual(r.handle_housing_rendered(operator_authorized=True,query_items=q)['data']['reason'],'unexpected_query_parameter')
    def test_path_allowlist(self):
        with self.assertRaises(ValueError):s.read_pinned('../PUBLIC_RENDERED_RECEIPT.json')
    def test_receipt_or_payload_tamper(self):
        # All mutated copies are disposable local temporary files; no original touched.
        for name in s.PINS:
            with tempfile.TemporaryDirectory() as td:
                t=Path(td).resolve()
                (t/'data').mkdir()
                for n in s.PINS: shutil.copyfile(s.ROOT/'data'/n,t/'data'/n)
                target=t/'data'/name
                b=target.read_bytes();target.write_bytes(b.replace(b'1191',b'9999',1))
                with patch.object(s,'ROOT',t):
                    self.assertFalse(s.assemble()['authorized'])
    def test_missing_source(self):
        with tempfile.TemporaryDirectory() as td,patch.object(s,'ROOT',Path(td).resolve()):
            self.assertFalse(s.assemble()['authorized'])
    def test_reparse_failclosed(self):
        with patch.object(s,'not_reparse',return_value=False):
            self.assertFalse(s.assemble()['authorized'])
if __name__=='__main__': unittest.main(verbosity=2)
