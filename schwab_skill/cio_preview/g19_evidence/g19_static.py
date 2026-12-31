"""Fixed sanitized public G19 release snapshot; exact hashes before parsing."""
from pathlib import Path
import hashlib,json,stat
ROOT=Path(__file__).absolute().parent
MAX_READ=262144
PINS={'SANITIZED_G19.json': ('a65ff19146cfbe4e417b626f8216366d3134bbf7cc1366a4806ea77abae4f73b', 164035), 'RECEIPT.json': ('90b041edc8c92bbdc10b44d79a3fbcb24d34c6e18354f83f0d60b18824c280e1', 399), 'INDEPENDENT_VALIDATION.json': ('bfff44ad659058e7b247be2a0e21e0fe63281ecfaebf85e088373e2c819d486f', 769), 'VALIDATION.json': ('dd9a6fcfe3a3a47f9109039379c11009650ecd9f4e2f87fb3820a528a162a86d', 7574), 'PUBLIC_TRANSFER_MANIFEST.json': ('5b75af60830f1002d37c31a34f3f7673b21970d0b6e9f1f7503d367fde3cbc32', 884), 'g19_payload.json': ('d0f96b7f6c3d3c622594925a99d3387377f92886c2268036222b41d0fb05dadc', 30530)}
DIGEST="36120638436d679abb1bb9f5af71565cf6cfa926171ee30a48747062783b2394"
def closed(reason):return {"schema_id":"research_fed_g19_release_v1","status":"unavailable","authorized":False,"reason":reason,"research_only":True,"read_only":True,"promotion":False,"alpha_claim":False,"pit_qualified":False,"latest_vintage_verified":False,"tables":[]}
def plain(path):
    s=path.lstat();return not(stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&1024)
def read_pinned(name):
    if name not in PINS:raise ValueError("invalid evidence")
    digest,n=PINS[name]
    if not 0<n<=MAX_READ:raise ValueError("bound")
    path=ROOT/"data"/name
    if not all(plain(x) for x in (path,*path.parents)) or path.resolve()!=path or not path.is_file() or path.stat().st_size!=n:raise ValueError("noncanonical evidence")
    with path.open("rb") as f:raw=f.read(n+1)
    if len(raw)!=n or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("evidence pin mismatch")
    return raw
def assemble():
    try:
        b={n:read_pinned(n) for n in PINS};s=json.loads(b["SANITIZED_G19.json"]);rec=json.loads(b["RECEIPT.json"]);review=json.loads(b["INDEPENDENT_VALIDATION.json"]);tests=json.loads(b["VALIDATION.json"]);d=json.loads(b["g19_payload.json"])
        for e in json.loads(b["PUBLIC_TRANSFER_MANIFEST.json"]):
            if e["name"] in b and (e["bytes"]!=len(b[e["name"]]) or e["sha256"].lower()!=hashlib.sha256(b[e["name"]]).hexdigest()):return closed("transfer_mismatch")
        tables=[];n=0;unknown=0;rows=0
        for t in s["tables"]:
            cols=[{k:c[k] for k in ("period","period_type","revision_status")} for c in t["columns"]];out=[]
            if len(cols)!=13:return closed("period_mismatch")
            for r in t["rows"]:
                if len(r["cells"])!=13:return closed("cell_mismatch")
                for c,col in zip(r["cells"],cols):
                    if any(c[k]!=col[k] for k in col):return closed("period_mismatch")
                    if c["status"]=="not_available":
                        if c["printed"]!="n.a." or c["numeric"] is not None:return closed("cell_mismatch")
                        unknown+=1
                    elif c["status"]=="value" and float(c["printed"].replace(",",""))==c["numeric"]:n+=1
                    else:return closed("cell_mismatch")
                out.append({"id":r["row_id"],"label":r["label_printed"],"measure":r["measure"],"unit":r["unit_printed"],"basis":r["sa_nsa"],"component":r["component"],"printed":[c["printed"] for c in r["cells"]],"values":[c["numeric"] for c in r["cells"]]});rows+=1
            tables.append({"id":t["table_id"],"title":t["title_printed"],"unit":t["unit_printed"],"basis":t["seasonal_basis_printed"],"columns":cols,"rows":out})
        if (len(tables),rows,n,unknown)!=(4,23,283,16) or tables!=d["tables"]:return closed("scope_mismatch")
        latest={k:{n:x["numeric"] for n,x in v.items()} for k,v in s["october_2026_preliminary_snapshot"].items() if isinstance(v,dict)}
        if latest!=d["latest"] or rec["sha256"]!=review["source_sha256"] or rec["bytes"]!=review["source_bytes"] or rec["sha256"]!=d["laptop_raw_reported_sha256"] or rec["exact_url"]!=d["source_url"] or tests["summary"]["tests_passed"]!=69 or review["independent_exact_cells"]!=299:return closed("receipt_mismatch")
        if d["source_raw_local_bytes"] is not None or d["source_raw_local_sha256"] is not None or d["release_time_printed"] is not None:return closed("scope_mismatch")
        raw=json.dumps({k:x for k,x in d.items() if k!="payload_digest"},sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
        if d["payload_digest"]!=DIGEST or hashlib.sha256(raw).hexdigest()!=DIGEST:return closed("payload_digest_mismatch")
        return d
    except (OSError,ValueError,KeyError,TypeError,RuntimeError):return closed("evidence_unavailable")
