"""Staged source registry: trusted operator host plus eight verified mounts."""
from pathlib import Path
import json,hashlib,stat
ROOT=Path(__file__).resolve().parent
SHA='5970cbe299e1e3b74b73b09a0400005d79fe592f8baa93b871910daa3b87dc4b'
SIZE=40858
DIGEST='41fcad823cb3649b722f57c1bdb20b10635871eb249c18fc3c5af08a2bf80c04'
SCHEMA="research_source_registry_v1"
SOURCE_IDS=('source_coverage_catalog', 'cached_screener_leadership', 'company_profit_bridge_AAPL', 'company_profit_bridge_NVDA', 'company_profit_bridge_CVX', 'alphabet_profit_bridge', 'fundamentals_comparison_ttm', 'labor_macro', 'inflation_cpi', 'retail_sales', 'valuation_scope', 'cvx_reconciled_history', 'ppi_macro', 'annual_cash_conversion', 'weekly_stage_context', 'current_sector_breadth', 'cvx_annual_tagged_cash', 'housing_rendered', 'bea_pce_release', 'fed_g17_table11', 'msft_annual_tagged_cash', 'treasury_nominal_par_curve', 'bls_jolts', 'bea_gdp_release', 'bls_eci_table_a', 'fed_g19_release')
MOUNTS=('bea_pce_release', 'fed_g17_table11', 'msft_annual_tagged_cash', 'treasury_nominal_par_curve', 'bls_jolts', 'bea_gdp_release', 'bls_eci_table_a', 'fed_g19_release')

def closed(reason):
    return {"schema_id":SCHEMA,"as_of":"2026-12-29","audience":"operator","status":"unavailable","reason":reason,"authorized":False,"promotion":False,"qualification":False,"alpha_claim":False,"sources":[],"registered_rows":0,"payload_digest":None}

def canonical(payload):
    return json.dumps({k:v for k,v in payload.items() if k!="payload_digest"},sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()

def matches(payload):
    return isinstance(payload,dict) and payload.get("schema_id")==SCHEMA and payload.get("as_of")=="2026-12-29" and payload.get("audience")=="operator" and payload.get("authorized") is True and payload.get("promotion") is False and payload.get("qualification") is False and payload.get("alpha_claim") is False and payload.get("registered_rows")==26 and payload.get("deployed_registered_rows")==18 and payload.get("staged_candidate_rows")==8 and payload.get("existing_catalog_sources")==16 and payload.get("new_products_live_availability_claim") is False and payload.get("present_on_deployed_parent") is False and payload.get("staged_until_root_activates") is True and tuple(payload.get("required_mount_ids",[]))==MOUNTS and tuple(row.get("id") for row in payload.get("sources",[]) if isinstance(row,dict))==SOURCE_IDS and payload.get("payload_digest")==DIGEST and hashlib.sha256(canonical(payload)).hexdigest()==DIGEST

def bounded_read():
    path=ROOT/"out"/"source_registry.json"
    try:
        if path.resolve()!=path.absolute():return None
        for part in (path,*path.parents):
            s=part.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&1024:return None
        if not path.is_file() or path.stat().st_size!=SIZE:return None
        with path.open("rb") as handle:
            raw=handle.read(SIZE+1)
        return raw if len(raw)==SIZE and hashlib.sha256(raw).hexdigest()==SHA else None
    except (OSError,RuntimeError):
        return None

def load_canonical_payload(*, operator_authorized=False, all_four_hosts_verified=False, all_five_hosts_verified=False, all_three_hosts_verified=False, trusted=None, incoming=None):
    del trusted,incoming
    if operator_authorized is not True or all_four_hosts_verified is not True or all_five_hosts_verified is not True or all_three_hosts_verified is not True:
        return None
    raw=bounded_read()
    if raw is None:return None
    try:
        payload=json.loads(raw.decode("utf-8"))
        return payload if matches(payload) else None
    except (ValueError,TypeError,AttributeError,UnicodeError):
        return None
