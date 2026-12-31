"""Isolated semicap lane only. Never dispatches to generic history or caller-selected paths."""
from pathlib import Path
import hashlib, stat, json
from core.cio_evidence_paths import evidence_dir as _evidence_dir
ROOT = _evidence_dir("semicap_history")
SOURCE_REPORT = "report150_semicap_operating_history.md"
REPORT_SHA = "10851a56dd5bdf1c61ec167ae167ef0581631b19762f151fc397dcf4b7127f8d"
MANIFEST_SHA = "ad963cf829acdb603cd8739f8cebd171cbaa7f3e2dad0440b33269eeb6797a28"
TICKERS = frozenset({"AMAT","LRCX","KLAC","ACMR","AEHR"})
AS_OF = "2026-12-29"
PROFILE = "semicap_candidate_quarantine"
LOADER_PIN = {'sha256': 'ab95133c9eee65b557dd1f2b40ce16807bcb2f0c64bc742bbc20c6e03946f540', 'bytes': 4991}
def closed(reason):
    return {"schema_id":"research_company_operating_history_v1","source_profile":PROFILE,"as_of":AS_OF,"ticker":None,"status":"unavailable","ok":False,"reason":reason,"quarters":[],"receipts":[],"read_only":True,"pit_certified":False,"pit_eligible":False,"backtest_eligible":False,"promotion":False,"production_integration":False,"alpha":None}
def read_exact(name, size, sha):
    # All locations are constants chosen above; no caller-selected paths.
    p=ROOT/name
    if p.resolve()!=p.absolute(): raise ValueError("noncanonical_source")
    for item in (p,*p.parents):
        st=item.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400: raise ValueError("reparse_source")
    if not stat.S_ISREG(p.stat().st_mode): raise ValueError("not_regular")
    with p.open("rb") as fh: raw=fh.read(size+1)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=sha: raise ValueError("source_pin_mismatch")
    return raw
def semicap_history(request,ticker,as_of):
    if ticker not in TICKERS or as_of!=AS_OF: return closed("scope_not_reviewed")
    items=list(request.query_params.multi_items())
    if sorted(items)!=sorted([("ticker",ticker),("as_of",as_of)]): return closed("unexpected_or_repeated_query")
    try:
        read_exact(SOURCE_REPORT,9102,REPORT_SHA)
        raw_manifest=read_exact("SOURCE_MANIFEST.json",4094,MANIFEST_SHA)
        manifest=json.loads(raw_manifest)
        if manifest["files"]["load_history.py"]!=LOADER_PIN: raise ValueError("loader_manifest_mismatch")
        loader_raw=read_exact("load_history.py",LOADER_PIN["bytes"],LOADER_PIN["sha256"])
        # Execute only source bytes that were just checked, not an imported mutable/pycache module.
        ns={"__name__":"semicap_exact_source_snapshot"}
        exec(compile(loader_raw,"semicap_report150_verified_loader","exec"),ns)
        data=ns["load_history"](ticker,as_of,audience="operator")
        if data.get("ticker")!=ticker or data.get("source_profile")!=PROFILE or data.get("status") not in {"ok","partial"}: return closed("pinned_snapshot_unavailable")
        return data
    except (OSError,ValueError,KeyError,TypeError,AttributeError): return closed("pinned_snapshot_unavailable")

