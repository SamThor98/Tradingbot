import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0, r'D:\TradingBot_cio_weekly_cvx_pivot_combined_20261230')
import cvx_annual_cash_static as m
from starlette.datastructures import QueryParams

class StaticTests(unittest.TestCase):
    def test_exact_static_and_scope(self):
        d=m.assemble('CVX',m.CUTOFF)
        self.assertEqual(d['receipt_count'],12)
        self.assertEqual(d['rows'][0]['simple_cfo_minus_tagged_productive_asset_payments_usd'],16592000000)
        self.assertEqual(d['comparison']['status'],'unknown')
        self.assertFalse(d['promotion'])
        with patch.object(m,'load',side_effect=AssertionError('must not read')):
            self.assertEqual(m.assemble('AAPL',m.CUTOFF)['status'],'unavailable')
            self.assertEqual(m.assemble('CVX','2024-01-01')['status'],'invalid')
    def test_bound_and_reparse_guard(self):
        self.assertIsNone(m.allowlisted('../cvx_annual_cash.json'))
        self.assertIsNone(m.allowlisted('manifest.json'))
        with patch.object(m,'path_chain_plain',return_value=False):
            self.assertIsNone(m.load())
        with patch.object(m,'bounded_read',return_value=b'{}'):
            self.assertIsNone(m.load())
        with patch.object(m,'bounded_read',return_value=None):
            self.assertEqual(m.assemble('CVX',m.CUTOFF)['status'],'unavailable')
    def test_receipt_original_exact(self):
        p=Path(__file__).resolve().parent/'out'/'cvx_annual_cash.json'
        b=p.read_bytes();self.assertEqual(hashlib.sha256(b).hexdigest(),m.SHA)
        self.assertEqual(json.loads(b),m.load())
        for row in m.load()['rows']:
            self.assertIsNone(row['issuer_face_revenue_caption'])
            self.assertIsNone(row['conventional_fcf'])
            self.assertIsNone(row['operating_income'])
            self.assertIsNone(row['operating_margin'])
    def test_query_contract(self):
        # Source-level query predicate, no parent route imports or network.
        import ast
        f=Path(__file__).resolve().parent/'cvx_annual_cash_route.py'
        tree=ast.parse(f.read_text(encoding='utf-8-sig'))
        predicate=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='query_ok')
        ns={};exec(compile(ast.Module(body=[predicate],type_ignores=[]),'query','exec'),ns)
        q=ns['query_ok'];self.assertTrue(q(QueryParams('ticker=CVX&as_of=2026-12-29')))
        for bad in ('ticker=CVX','ticker=CVX&as_of=2026-12-29&tenant=x','ticker=CVX&ticker=CVX&as_of=2026-12-29'):
            self.assertFalse(q(QueryParams(bad)))
if __name__=='__main__': unittest.main()
